// The active manual event's real version 1 to version 2, replayed on copies of the stored data (plan
// docs/superpowers/plans/2026-12-02-fuels-manual-event-step-2.md (private; not in the public repository),
// Task 8; ruling R10). Not part of npm test or the gate:
// it runs once, for the hand-over, against the owner's main folder, which it only reads.
//
//   cd frontend; npm run build
//   node tests/browser/event-follow-replay.mjs --source <the main folder> --out <a new folder>
//
// Before anything else it lists every file of the source's data/event-inbox/**, data/fuels/snapshots/*.json and
// data/fuels/weekly/*.json with its SHA-256, size and modification time, and it lists them again at the end: they must
// be identical. Everything it writes is below --out, which must not exist yet: two review roots (served-1280 and
// served-390), each started by tests/review_browser_server.py --event-replay <source> in the local-operator mode, which
// copies those files below the root (the price and weekly snapshots only up to the newest one version 2 cites, its
// as_of; a later one is left out and listed), verifies each copy's SHA-256 against its source and stages the committed
// event's versions 1 and 2, whatever later versions it has (tests/event_follow_replay.py); the event ledger below each
// root; the screenshots in shots/; replay-summary.txt and
// replay-record.json. At each stage manual_event_view.check runs on the copy (python tests/event_follow_replay.py check);
// a result other than the expected one stops the run and is reported as it is. The path, at 1280 and at 390 px:
// 1 Follow version 1 with a note, then Close… from My tracking; 2 version 2 moves in: "Updated after you closed it" with
// its line and Reopen; 3 Reopen and a note on version 2: the line is gone and the thread is open with the other
// follow-ups; 4 Close… on version 2, then the identical refresh moves in: no line, the feed row unchanged, no "Newer
// data is held"; 5 version 3 moves in: no line; 6 the uncited stage moves in (Task 10: the price and weekly payloads two
// days later, WTI a weekday later and crude oil input a week later, series version 2 does not cite): no line, the feed
// row unchanged, no "Newer data is held". At 1280 a competing pair follows: two tabs on the event page, A saves, B is
// refused with 409 and keeps its words. Every owner text is a marked test value without a digit. The tabs are
// event-follow-tabs.mjs's.
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { chromeTabs } from "./event-follow-tabs.mjs";
import { chromePath, freePort, sleep, tree } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const option = (name) => { const at = process.argv.indexOf(name); return at > 1 ? process.argv[at + 1] : undefined; };
if (!option("--source") || !option("--out")) {
  throw new Error("usage: node tests/browser/event-follow-replay.mjs --source <main folder> --out <a new folder>");
}
const source = resolve(option("--source"));
const out = resolve(option("--out"));
const inside = (path, folder) => { const there = relative(folder, path); return there === "" || (!there.startsWith("..")
  && !there.includes(`:`) && !there.startsWith(sep)); };
if (existsSync(out)) throw new Error(`--out must be a new folder; ${out} exists`);
if (inside(out, source) || inside(source, out)) throw new Error("--out must lie outside the source, and the source outside it");
if (!existsSync(join(source, "data", "event-inbox"))) throw new Error(`${source} holds no data/event-inbox`);
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const EVENT = "refinery-runs-and-distillate";
const TITLE = "U.S. refineries: high run rates and a shift to middle distillates";
const PAGE = `/events/event/${EVENT}`;
const API_EVENT = `/api/events/manual/${EVENT}`;
const NOTES = `/api/events/manual/${EVENT}/notes`;
const CLOSINGS = `/api/events/manual/${EVENT}/closings`;
const S = "section#follow";
const TARGETS = ":is(button, input, select, summary, a[data-reopen], a[data-reload], a[data-open-latest])";
const FEED_ROW = `li[data-home-item="event:${EVENT}"]`;
const TRACK_ROW = `#desk-tracking li[data-waiting="event"][data-thread="manual_event:${EVENT}"]`;
const STALE = "The parent is not the latest record; reload to see it";  // follow_ups.STALE
const V2_ON = "2026-11-18T05:56:40.261983+00:00";  // The brief's expectation for version 2's change.
const UPDATED = "Updated 18 Nov 2026 · new observation";
const CLOSED_LINE = /^Closed \d{1,2} [A-Z][a-z]{2} \d{4}\. A note saved here opens it again\.$/;
const AFTER_V2 = [[], [["new_observation", V2_ON]]];
const WORDS = {  // The owner's words in this replay: marked test values without a digit.
  follow: "TEST VALUE: replay, following the event on its first version.",
  close: "TEST VALUE: replay, closing the follow-up before the update.",
  reopen: "TEST VALUE: replay, reopened after the verified update.",
  closeAgain: "TEST VALUE: replay, closing it on the version with the update.",
  tabA: "TEST VALUE: replay, tab A saves first.", tabB: "TEST VALUE: replay, tab B saves second.",
};
const DESKTOP = { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false };
const PHONE = { width: 390, height: 844, deviceScaleFactor: 1, mobile: true };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const formatDay = (iso) => { const d = new Date(iso); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };

const q = JSON.stringify;
const same = (a, b) => q(a) === q(b);
const sha = (path) => createHash("sha256").update(readFileSync(path)).digest("hex");
class Stop extends Error {}
const started = new Date();
const results = [];  // {step, name, ok, detail}
const stages = [];  // manual_event_view.check at each stage
const servers = [];
const children = [];
const requests = [];  // Every request of every tab: {tab, id, method, url, headers, body}.
const statuses = new Map();
const errors = [];
const dialogs = [];
const bases = [];
let step = "start";
let stopped = null;
const check = (name, ok, detail = "") => {
  results.push({ step, name, ok: Boolean(ok), detail: ok ? "" : detail });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};

// ---------------------------------------------------------------- the source, only read

/** The source files the replay reads, relative to the folder, as tests/event_follow_replay.py lists them without an
 * as_of: those it copies and those it leaves out (stage.json says which). */
function sourceFiles(folder) {
  const found = [];
  const walk = (at) => {
    for (const name of readdirSync(join(folder, at))) {
      const path = `${at}/${name}`;
      if (statSync(join(folder, path)).isDirectory()) walk(path); else found.push(path);
    }
  };
  walk("data/event-inbox");
  for (const at of ["data/fuels/snapshots", "data/fuels/weekly"]) {
    for (const name of readdirSync(join(folder, at))) {
      if (name.endsWith(".json") && statSync(join(folder, at, name)).isFile()) found.push(`${at}/${name}`);
    }
  }
  return found.sort();
}
const inventory = (folder) => Object.fromEntries(sourceFiles(folder).map((path) => {
  const full = join(folder, path);
  const stat = statSync(full);
  return [path, { sha256: sha(full), bytes: stat.size, mtime: stat.mtime.toISOString(), mtime_ms: stat.mtimeMs }];
}));
const sourceBefore = inventory(source);
mkdirSync(out, { recursive: true });
const shots = join(out, "shots");
mkdirSync(shots);
writeFileSync(join(out, "source-before.json"), `${JSON.stringify(sourceBefore, null, 1)}\n`);

const git = (...args) => spawnSync("git", ["-C", repo, ...args], { encoding: "utf8" });
const checkout = { head: git("rev-parse", "HEAD").stdout.trim(), branch: git("branch", "--show-current").stdout.trim(),
  eventClean: git("status", "--porcelain", "--", `content/events/${EVENT}`).stdout.trim() === ""
    && git("diff", "--quiet", "HEAD", "--", `content/events/${EVENT}`).status === 0 };

// ---------------------------------------------------------------- the review servers and the files they read

async function startServer(name) {
  const folder = join(out, name);
  mkdirSync(folder);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const child = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", folder, "--port", String(port),
    "--event-replay", source], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(child);
  let up = false;
  for (let i = 0; i < 600 && !up && child.exitCode === null; i++) {
    try { up = (await fetch(`${base}/api/session`)).status < 500; } catch { await sleep(200); }
  }
  if (!up) throw new Stop(`The review server for ${name} did not start (exit ${child.exitCode}); nothing was served.`);
  bases.push(base);
  const others = () => ({ followUps: tree(join(folder, "follow-ups")),
    rounds: tree(join(folder, "research-notes", "release-rounds")) });
  const server = { name, base, folder, others, before: others(),
    stage: JSON.parse(readFileSync(join(folder, "stage.json"), "utf8")) };
  servers.push(server);
  return server;
}
const read = async (server, path) => (await fetch(`${server.base}${path}`, { headers: { Accept: "application/json" } })).json();
const eventDir = (server) => join(server.folder, "content", "events", EVENT);
/** Move a staged version (v2, v3) into the event's folder: its file first, then the index that names it. */
function moveVersion(server, which) {
  const from = join(server.folder, "staged", which);
  renameSync(join(from, `${which}.json`), join(eventDir(server), `${which}.json`));
  renameSync(join(from, "index.json"), join(eventDir(server), "index.json"));
}
/** Move staged snapshots (`same-data`, the identical refresh; `uncited`, series version 2 does not cite) into the
 * copies' price and weekly folders; returns each moved snapshot id. */
function moveSnapshots(server, which) {
  const moved = {};
  for (const [folder, into] of [["fuels-snapshots", "data/fuels/snapshots"], ["fuels-weekly", "data/fuels/weekly"]]) {
    const from = join(server.folder, "staged", which, folder);
    for (const name of readdirSync(from)) {
      renameSync(join(from, name), join(server.folder, into, name));
      moved[folder] = name.replace(/\.json$/, "");
    }
  }
  return moved;
}
const ledgerFiles = (server) => {
  const folder = join(server.folder, "event-follow-ups");
  return existsSync(folder) ? readdirSync(folder).filter((name) => /^\d{6}\.json$/.test(name)).sort()
    .map((name) => ({ file: name, ...JSON.parse(readFileSync(join(folder, name), "utf8")) })) : [];
};
/** manual_event_view.check on the copy as it stands, against the brief's expectation; another result stops the run. */
function expectCheck(server, label, expected, result = null) {
  if (result === null) {
    const run = spawnSync(python, ["-B", join(repo, "tests/event_follow_replay.py"), "check", server.folder],
      { cwd: repo, encoding: "utf8" });
    if (run.status !== 0) throw new Stop(`${label}: the check did not run: ${run.stderr}`);
    result = JSON.parse(run.stdout);
  }
  const changes = result.versions.map((version) => version.changes.map((change) => [change.reason, change.on]));
  stages.push({ server: server.name, label, complete: result.complete, refusals: result.refusals,
    versions: result.versions.map((version) => ({ version: version.version, sha256: version.sha256,
      changes: version.changes.map((change) => ({ reason: change.reason, on: change.on, what: change.what })) })) });
  const ok = result.complete && same(changes, expected);
  check(`${label}: manual_event_view.check on the copy is complete, with the changes ${q(expected)}`, ok,
    q({ complete: result.complete, refusals: result.refusals, changes }));
  if (!ok) {
    throw new Stop(`${label}: manual_event_view.check gave complete=${result.complete}, refusals ${q(result.refusals)}, `
      + `changes ${q(changes)}; the expectation was complete, with ${q(expected)}. The run stopped here.`);
  }
}

// Headless Chrome, one socket per tab (event-follow-tabs.mjs): every tab records into the lists above.
const { startBrowser, newTab } = chromeTabs({ requests, statuses, errors, dialogs }, children, DESKTOP);

// ---------------------------------------------------------------- what the pages show

const pageReady = (version) => `!!document.querySelector('article.me-page[data-version="${version}"]')
  && document.querySelector(${q(S)})?.dataset.followState === "ready"`;
const HOME = `!!document.querySelector("#desk-tracking #desk-open-follow-ups") && !!document.querySelector("#home-older")`;
const sectionOf = (t) => t.evaluate(`(() => { const s = document.querySelector(${q(S)}); if (!s) return null;
  const words = (e) => e?.textContent.replace(/\\s+/g, " ").trim() ?? null;
  const form = s.querySelector('form[data-form="event-note"]'); const field = form?.querySelector('textarea[data-field="text"]');
  const box = field?.getBoundingClientRect();
  return { offer: s.dataset.offer ?? null, thread: s.dataset.threadState ?? null, line: words(s.querySelector("p[data-thread]")),
    updatedAfter: words(s.querySelector("[data-updated-after-closing]")),
    openers: [...s.querySelectorAll("button[data-open-form]")].map((b) => b.dataset.openForm + ":" + b.textContent.trim()),
    close: !!s.querySelector("button[data-close]"), saved: words(s.querySelector("[data-note-saved]")),
    records: [...s.querySelectorAll("li[data-record]")].map((li) => ({ kind: li.dataset.recordKind,
      version: words(li.querySelector("[data-record-version]")),
      words: words(li.querySelector("[data-note-text], [data-closing-words]")) })),
    form: form ? { kind: form.dataset.formKind, heading: words(form.querySelector("h3")),
      once: words(form.querySelector("[data-saved-once]")), save: words(form.querySelector("button[data-save]")),
      words: field?.value ?? null, readOnly: field?.readOnly ?? null, focused: document.activeElement === field,
      inView: !!box && box.top >= 0 && box.bottom <= innerHeight, message: words(form.querySelector("[data-note-message]")) }
      : null }; })()`);
const trackingOf = (t) => t.evaluate(`(() => { const area = document.querySelector("#desk-tracking"); if (!area) return null;
  const words = (e) => e?.textContent.replace(/\\s+/g, " ").trim() ?? null;
  const group = area.querySelector('ul[data-track-group="updated"]'); const row = area.querySelector(${q(TRACK_ROW)});
  const later = [...area.querySelectorAll('[data-track-empty], li[data-track="due"], #desk-open-follow-ups')];
  const list = area.querySelector("#desk-open-follow-ups");
  return { group: group ? { name: words(group.previousElementSibling), above: later.every((e) =>
      group.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING) } : null,
    updated: [...area.querySelectorAll('li[data-track="updated"]')].map((li) => { const title = li.querySelector(".desk-track-title a");
      const reopen = li.querySelector("a[data-reopen]"); return { key: li.dataset.trackKey, title: words(title),
        href: title?.getAttribute("href") ?? null, line: words(li.querySelector("[data-updated-line]")),
        reopen: words(reopen), reopenHref: reopen?.getAttribute("href") ?? null }; }),
    open: row ? { basis: words(row.querySelector("[data-basis-line]")), close: !!row.querySelector("button[data-close]"),
      inList: row.closest("#desk-open-follow-ups") === list && !!list } : null,
    openList: list ? { summary: words(list.querySelector("summary")), rows: [...list.querySelectorAll("ol > li")]
      .map((li) => li.dataset.waiting + ":" + (li.dataset.thread ?? "")) } : null,
    basisChanged: !!area.querySelector('li[data-track="changed"][data-track-key="event:${EVENT}:basis"]'),
    closed: [...area.querySelectorAll("li[data-closing] [data-closed-version]")].map(words),
    saved: words(area.querySelector("[data-closing-saved]")) }; })()`);
/** The event's feed row: in the feed or under Older events (opened, and paged, until the row is shown). */
async function feedPlace(t) {
  const look = () => t.evaluate(`(() => { const row = document.querySelector(${q(FEED_ROW)}); if (!row) return null;
    const words = (e) => e?.textContent.replace(/\\s+/g, " ").trim() ?? null; const list = row.closest("ol[data-home-list]");
    const rows = list ? [...list.children].filter((li) => li.matches("li[data-home-item]")) : [];
    return { list: list?.dataset.homeList ?? null, at: rows.indexOf(row), tag: words(row.querySelector("[data-updated] .home-tag")),
      updated: words(row.querySelector("[data-updated]")) }; })()`);
  let found = await look();
  for (let i = 0; i < 40 && !found; i++) {
    await t.evaluate(`(() => { const older = document.querySelector("#home-older");
      if (older && !older.open) { older.querySelector("summary").click(); return true; }
      document.querySelector("button[data-show-more]")?.click(); document.querySelector("button[data-older-more]")?.click();
      return true; })()`);
    await sleep(250);
    found = await look();
  }
  return found;
}
const apiPlace = (desk) => {
  for (const list of ["items", "older"]) {
    const rows = desk.news?.[list] ?? [];
    const at = rows.findIndex((item) => item.id === `event:${EVENT}`);
    if (at >= 0) return { list, at, at_time: rows[at].at, update: rows[at].update };
  }
  return null;
};
const openStrip = (t) => t.evaluate(`(() => { const strip = document.querySelector("button[data-tracking-strip]");
  if (!strip) return null; if (strip.getAttribute("aria-expanded") !== "true") strip.click();
  return strip.textContent.replace(/[▸▾]/g, "").replace(/\\s+/g, " ").trim(); })()`);
const openFolds = async (t) => {
  await t.evaluate(`document.querySelectorAll("#desk-tracking details").forEach((d) => { d.open = true; })`);
  await sleep(200);
};
async function closeWith(t, scope, words) {
  await t.click(`${scope} button[data-close]`);
  await t.waitFor(`!!document.querySelector(${q(`${scope} textarea[data-field="closing"]`)})`);
  await t.focus(`${scope} textarea[data-field="closing"]`);
  await t.type(words);
  await t.click(`${scope} form[data-close-form] button[type="submit"]`);
  await t.waitFor(`!!document.querySelector(${q(`${scope} button[data-confirm-close]`)})`);
  await t.click(`${scope} button[data-confirm-close]`);
}
async function openNote(t, opener, words) {
  await t.click(`${S} button[data-open-form="${opener}"]`);
  await t.waitFor(`!!document.querySelector(${q(`${S} form[data-form="event-note"] textarea[data-field="text"]`)})`);
  await t.focus(`${S} textarea[data-field="text"]`);
  await t.type(words);
}
const savedNote = (words) => `!!document.querySelector(${q(S)}) && !document.querySelector(${q(`${S} form[data-form="event-note"]`)})
  && [...document.querySelectorAll(${q(`${S} [data-note-text]`)})].some((p) => p.textContent.trim() === ${q(words)})`;
const posted = (from, path) => requests.slice(from).filter((r) => r.method === "POST" && new URL(r.url).pathname === path)
  .map((r) => ({ ...r, json: JSON.parse(r.body ?? "null") }));
const originOf = (version, sha256) => ({ id: EVENT, version, sha256 });
const sameOrigin = (a, b) => !!a && !!b && a.id === b.id && a.version === b.version && a.sha256 === b.sha256;
const intoView = (selector, block = "start") => `document.querySelector(${q(selector)})?.scrollIntoView({ block: "${block}" });`;
async function shot(t, name, subject = "") {
  try {
    await t.front();
    if (subject) await t.evaluate(`(() => { ${subject} })(); true`);
    await sleep(500);
    const picture = await Promise.race([t.send("Page.captureScreenshot", { format: "png" }),
      sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
    writeFileSync(join(shots, `${name}.png`), Buffer.from(picture.data, "base64"));
  } catch (error) { console.log(`NOTE  no screenshot ${name}: ${error.message}`); }
}

// ---------------------------------------------------------------- the path

async function path(server, t, width) {
  const W = String(width);
  const phone = width === PHONE.width;
  const home = async () => {
    await t.go(server, "/", HOME);
    const strip = phone ? await openStrip(t) : null;
    await openFolds(t);
    return strip;
  };
  const fitsPhone = async (label, selector) => {
    if (!phone) return;
    const small = await t.small(selector);
    check(`[${W}] ${label}: no sideways scroll, targets at least 44 px`, await t.fits() && small.length === 0, q(small));
  };
  await t.width(phone ? PHONE : DESKTOP);

  step = `${W} 0 start`;
  const v1 = await read(server, API_EVENT);
  check(`[${W}] 0. the copy serves version 1 only, and no event follow-up is stored`, v1.version === 1 && v1.latest === 1
    && ledgerFiles(server).length === 0, q({ version: v1.version, latest: v1.latest }));
  expectCheck(server, `[${W}] 0. staged, version 1`, [[]], server.stage.check);

  step = `${W} 1 follow, close`;
  await t.go(server, PAGE, pageReady(1));
  const s1 = await sectionOf(t);
  check(`[${W}] 1. the event page says "You do not follow this event." and offers Follow…`, s1?.offer === "write"
    && s1.thread === "none" && s1.line === "You do not follow this event." && same(s1.openers, ["follow:Follow…"]), q(s1));
  let mark = requests.length;
  await t.click(`${S} button[data-open-form="follow"]`);
  await t.waitFor(`document.activeElement?.matches(${q(`${S} textarea[data-field="text"]`)}) ?? false`);
  const f1 = (await sectionOf(t)).form;
  check(`[${W}] 1. Follow… opens "Follow with a note" on version 1, the note field focused`, f1?.heading
    === "Follow with a note" && f1.once === "Saved once, on version 1, with this server's time." && f1.focused, q(f1));
  await fitsPhone("1. the opened form", `${S} ${TARGETS}`);
  await t.type(WORDS.follow);
  await shot(t, `1a-follow-form-${W}`, intoView(`${S} form[data-form="event-note"]`, "center"));
  await t.click(`${S} button[data-save]`);
  const saved1 = await t.waitFor(savedNote(WORDS.follow));
  const s1b = await sectionOf(t);
  const [note1] = posted(mark, NOTES);
  const stored1 = ledgerFiles(server);
  check(`[${W}] 1. saved on version 1: the thread open since its note's day with one note, and "Saved."`, saved1
    && same(s1b.records.map((r) => r.version), ["Saved on version 1"]) && s1b.thread === "open" && stored1.length === 1
    && s1b.line === `You follow this event since ${formatDay(stored1[0].saved_at)} · 1 note` && s1b.saved === "Saved.", q(s1b));
  check(`[${W}] 1. one POST whose origin is the page's read of version 1, with a request id; the stored record holds both`,
    posted(mark, NOTES).length === 1 && same(note1?.json.origin, originOf(1, v1.sha256))
    && /^[0-9a-f]{32}$/.test(note1?.json.request_id ?? "") && stored1[0]?.request_id === note1.json.request_id
    && sameOrigin(stored1[0]?.basis?.event, note1.json.origin), q(note1?.json));
  await shot(t, `1b-followed-${W}`, intoView(S));
  await home();
  const t1 = await trackingOf(t);
  check(`[${W}] 1. My tracking lists the thread in All open follow-ups, "Saved on version 1 · no verified update since", `
    + "with Close…", t1?.open?.basis === "Saved on version 1 · no verified update since" && t1.open.close
    && t1.open.inList && t1.group === null, q(t1));
  const drawn1 = (await read(server, "/api/desk")).follow_ups.events.threads.find((one) => one.id === EVENT)?.event;
  mark = requests.length;
  await closeWith(t, TRACK_ROW, WORDS.close);
  const closed1 = await t.waitFor(`!!document.querySelector("#desk-tracking [data-closing-saved]")
    && !document.querySelector(${q(TRACK_ROW)})`);
  await openFolds(t);
  const t1b = await trackingOf(t);
  const [close1] = posted(mark, CLOSINGS);
  check(`[${W}] 1. closed from My tracking: "Closed on version 1", no open row, no Updated group`, closed1
    && same(t1b.closed, ["Closed on version 1"]) && t1b.open === null && t1b.group === null, q(t1b));
  check(`[${W}] 1. the closing's origin is the version and SHA-256 the row was drawn with, version 1`,
    posted(mark, CLOSINGS).length === 1 && same(close1?.json.origin, originOf(drawn1?.version, drawn1?.sha256))
    && drawn1?.version === 1 && drawn1.sha256 === v1.sha256, q(close1?.json.origin));
  await shot(t, `1c-closed-${W}`, intoView("#desk-tracking"));

  step = `${W} 2 version 2`;
  moveVersion(server, "v2");
  expectCheck(server, `[${W}] 2. version 2 moved in`, AFTER_V2);
  const v2 = await read(server, API_EVENT);
  check(`[${W}] 2. the event reads version 2, its update a new observation on ${V2_ON}`, v2.version === 2 && v2.latest === 2
    && v2.update?.reason === "new_observation" && v2.update.on === V2_ON, q(v2.update));
  const strip2 = await home();
  const t2 = await trackingOf(t);
  check(`[${W}] 2. My tracking: "Updated after you closed it" above Due, with "${UPDATED}" and Reopen`,
    t2?.group?.name === "Updated after you closed it" && t2.group.above && t2.updated.length === 1
    && same(t2.updated[0], { key: `event:${EVENT}`, title: TITLE, href: PAGE, line: UPDATED, reopen: "Reopen",
      reopenHref: `${PAGE}#reopen` }), q(t2));
  if (phone) {
    check(`[${W}] 2. the strip counts it: "My tracking: 1 updated · …"`, strip2?.startsWith("My tracking: 1 updated · ")
      && !strip2.includes("cannot"), q(strip2));
    await fitsPhone("2. the Updated group and the strip",
      `#desk-tracking ul[data-track-group="updated"] ${TARGETS}, button[data-tracking-strip]`);
  }
  await shot(t, `2a-updated-after-closing-${W}`, intoView('#desk-tracking ul[data-track-group="updated"]', "center"));
  const row2 = await feedPlace(t);
  check(`[${W}] 2. the feed row's Updated words are the line's: "${UPDATED}"`, row2?.tag === UPDATED, q(row2));
  await shot(t, `2b-feed-row-${W}`, intoView(FEED_ROW, "center"));

  step = `${W} 3 reopen`;
  await home();
  await t.click("#desk-tracking a[data-reopen]");
  await t.waitFor(`${pageReady(2)} && !!document.querySelector(${q(`${S} form[data-form-kind="reopen"]`)})
    && document.activeElement?.matches(${q(`${S} textarea[data-field="text"]`)})`);
  await sleep(300);
  const s3 = await sectionOf(t);
  check(`[${W}] 3. Reopen lands on #reopen: "Reopen with a note" on version 2, the field focused and in view, the closed `
    + "thread's line", (await t.evaluate("location.pathname + location.hash")) === `${PAGE}#reopen`
    && s3.form?.kind === "reopen" && s3.form.heading === "Reopen with a note" && s3.form.save === "Save the note and reopen"
    && s3.form.once === "Saved once, on version 2, with this server's time." && s3.form.focused && s3.form.inView
    && s3.updatedAfter === `Updated after you closed it: ${UPDATED}`, q(s3));
  await fitsPhone("3. the Reopen form", `${S} ${TARGETS}`);
  await shot(t, `3a-reopen-form-${W}`, intoView(`${S} form[data-form="event-note"]`, "center"));
  mark = requests.length;
  await t.type(WORDS.reopen);
  await t.click(`${S} button[data-save]`);
  const saved3 = await t.waitFor(savedNote(WORDS.reopen));
  const s3b = await sectionOf(t);
  const [note3] = posted(mark, NOTES);
  check(`[${W}] 3. the note is saved on version 2 and the thread is open again, with two notes`, saved3
    && s3b.thread === "open" && / · 2 notes$/.test(s3b.line ?? "") && s3b.records.at(-1)?.version === "Saved on version 2"
    && same(note3?.json.origin, originOf(2, v2.sha256)), q({ s3b, origin: note3?.json.origin }));
  await home();
  const t3 = await trackingOf(t);
  check(`[${W}] 3. My tracking: the line is gone; the thread is open in All open follow-ups, saved on version 2; no `
    + "Basis changed row", t3?.group === null && t3.updated.length === 0 && t3.open?.inList
    && t3.open.basis === "Saved on version 2 · no verified update since" && !t3.basisChanged, q(t3));
  await shot(t, `3b-open-with-the-follow-ups-${W}`, intoView("#desk-open-follow-ups"));

  step = `${W} 4 close on version 2, identical refresh`;
  await t.go(server, PAGE, pageReady(2));
  mark = requests.length;
  await closeWith(t, S, WORDS.closeAgain);
  await t.waitFor(`document.querySelector(${q(S)})?.dataset.threadState === "closed"`);
  const s4 = await sectionOf(t);
  const [close4] = posted(mark, CLOSINGS);
  check(`[${W}] 4. closed on the event page, on version 2`, CLOSED_LINE.test(s4.line ?? "")
    && s4.records.at(-1)?.version === "Closed on version 2" && same(close4?.json.origin, originOf(2, v2.sha256)),
  q({ s4, origin: close4?.json.origin }));
  await home();
  const before4 = { row: await feedPlace(t), tracking: await trackingOf(t), api: apiPlace(await read(server, "/api/desk")) };
  check(`[${W}] 4. a closing on the version that carries the update lists nothing`, before4.tracking?.group === null
    && before4.tracking.updated.length === 0 && before4.row?.tag === UPDATED, q(before4));
  const moved = moveSnapshots(server, "same-data");
  expectCheck(server, `[${W}] 4. the identical refresh moved in`, AFTER_V2);
  const fuels4 = await read(server, "/api/fuels");
  const weekly4 = await read(server, "/api/fuels/weekly");
  check(`[${W}] 4. the server holds the identical refresh: the newest price snapshot and the weekly snapshot, new ids`,
    fuels4.snapshot?.id === moved["fuels-snapshots"] && q(weekly4).includes(moved["fuels-weekly"]), q(moved));
  await home();
  const after4 = { row: await feedPlace(t), tracking: await trackingOf(t), api: apiPlace(await read(server, "/api/desk")) };
  check(`[${W}] 4. after the refresh: no line, and the thread is still closed`, after4.tracking?.group === null
    && after4.tracking.updated.length === 0 && after4.tracking.open === null, q(after4.tracking));
  check(`[${W}] 4. the feed row still says "${UPDATED}", in the same place`, after4.row?.tag === UPDATED
    && same(after4.row, before4.row) && same(after4.api, before4.api), q({ before: before4, after: after4 }));
  await shot(t, `4a-feed-row-after-the-refresh-${W}`, intoView(FEED_ROW, "center"));
  await t.go(server, PAGE, pageReady(2));
  const page4 = await t.evaluate(`({ hint: !!document.querySelector("[data-newer-held]"),
    text: document.querySelector("article.me-page").textContent.includes("Newer data is held") })`);
  const s4b = await sectionOf(t);
  const v2again = await read(server, API_EVENT);
  check(`[${W}] 4. the event page has no "Newer data is held", and the thread shows no update after its closing`,
    !page4.hint && !page4.text && v2again.newer_held?.length === 0 && s4b.thread === "closed" && s4b.updatedAfter === null
    && CLOSED_LINE.test(s4b.line ?? ""), q({ page4, newer_held: v2again.newer_held, s4b }));
  await shot(t, `4b-event-page-after-the-refresh-${W}`, "window.scrollTo(0, 0);");
  await shot(t, `4c-follow-section-after-the-refresh-${W}`, intoView(S));

  step = `${W} 5 version 3`;
  moveVersion(server, "v3");
  expectCheck(server, `[${W}] 5. version 3 moved in`, [...AFTER_V2, []]);
  const v3 = await read(server, API_EVENT);
  check(`[${W}] 5. the event reads version 3: no change counted, its update still version 2's`, v3.version === 3
    && v3.changes.length === 0 && v3.update?.reason === "new_observation" && v3.update.on === V2_ON
    && v3.newer_held?.length === 0, q({ changes: v3.changes, update: v3.update, newer: v3.newer_held }));
  await home();
  const after5 = { row: await feedPlace(t), tracking: await trackingOf(t), api: apiPlace(await read(server, "/api/desk")) };
  check(`[${W}] 5. no line; the thread is still closed; the feed row keeps "${UPDATED}" and its place`,
    after5.tracking?.group === null && after5.tracking.updated.length === 0 && after5.tracking.open === null
    && after5.row?.tag === UPDATED && after5.row.list === before4.row?.list && after5.row.at === before4.row?.at
    && same(after5.api?.update, before4.api?.update) && after5.api?.list === before4.api?.list
    && after5.api?.at === before4.api?.at, q({ before: before4, after: after5 }));
  await shot(t, `5a-home-after-version-3-${W}`, intoView("#desk-tracking"));
  await t.go(server, PAGE, pageReady(3));
  const s5 = await sectionOf(t);
  check(`[${W}] 5. the event page on version 3: the thread closed, no update after its closing`, s5.thread === "closed"
    && s5.updatedAfter === null && CLOSED_LINE.test(s5.line ?? ""), q(s5));
  await fitsPhone("5. the event page on version 3", `${S} ${TARGETS}`);
  await shot(t, `5b-follow-section-version-3-${W}`, intoView(S));

  step = `${W} 6 uncited series`;
  const named = Object.values(server.stage.uncited).map((one) => one.series).join(" and ");
  const moved6 = moveSnapshots(server, "uncited");
  expectCheck(server, `[${W}] 6. the uncited series (${named}) moved in`, [...AFTER_V2, []]);
  const fuels6 = await read(server, "/api/fuels");
  const weekly6 = await read(server, "/api/fuels/weekly");
  check(`[${W}] 6. the server holds the uncited stage: the newest price snapshot and a weekly snapshot, new ids`,
    fuels6.snapshot?.id === moved6["fuels-snapshots"] && q(weekly6).includes(moved6["fuels-weekly"]), q(moved6));
  await home();
  const after6 = { row: await feedPlace(t), tracking: await trackingOf(t), api: apiPlace(await read(server, "/api/desk")) };
  const thread6 = (await read(server, "/api/desk")).follow_ups.events.threads.find((one) => one.id === EVENT);
  check(`[${W}] 6. My tracking as it was: no Updated group, no new line on the event's row, no Basis changed row, the `
    + "thread still closed", same(after6.tracking, after5.tracking) && after6.tracking?.group === null
    && !after6.tracking.basisChanged && thread6?.state === "closed" && thread6.line === null
    && thread6.since.length === 0 && thread6.marks.length === 0, q({ tracking: after6.tracking, thread: thread6 }));
  check(`[${W}] 6. the feed row keeps "${UPDATED}" and its place`, after6.row?.tag === UPDATED
    && same(after6.row, after5.row) && same(after6.api, after5.api), q({ before: after5, after: after6 }));
  await shot(t, `6a-feed-row-after-the-uncited-series-${W}`, intoView(FEED_ROW, "center"));
  await t.go(server, PAGE, pageReady(3));
  const page6 = await t.evaluate(`({ hint: !!document.querySelector("[data-newer-held]"),
    text: document.querySelector("article.me-page").textContent.includes("Newer data is held") })`);
  const s6 = await sectionOf(t);
  const v3again = await read(server, API_EVENT);
  check(`[${W}] 6. the event page has no "Newer data is held"; version 3's changes and update are as they were; the `
    + "thread shows no update after its closing", !page6.hint && !page6.text && v3again.newer_held?.length === 0
    && same(v3again.changes, v3.changes) && same(v3again.update, v3.update) && s6.thread === "closed"
    && s6.updatedAfter === null, q({ page6, newer_held: v3again.newer_held, s6 }));
  await fitsPhone("6. the event page after the uncited series", `${S} ${TARGETS}`);
  await shot(t, `6b-event-page-after-the-uncited-series-${W}`, "window.scrollTo(0, 0);");
  return v3;
}

/** Two tabs on the event page, each with a note open on the same thread: A saves, B is refused with 409 and keeps its
 * words; after a reload B lists A's note, and the ledger holds A's only. */
async function competing(server, A) {
  step = "1280 pair";
  await A.front();
  await A.go(server, PAGE, pageReady(3));
  await openNote(A, "add", WORDS.tabA);
  const B = await newTab("B");
  await B.go(server, PAGE, pageReady(3));
  await openNote(B, "add", WORDS.tabB);
  const count = ledgerFiles(server).length;
  await A.front();
  await A.click(`${S} button[data-save]`);
  const savedA = await A.waitFor(savedNote(WORDS.tabA));
  await B.front();
  const mark = requests.length;
  await B.click(`${S} button[data-save]`);
  await B.waitFor(`document.querySelector(${q(`${S} [data-note-message]`)})?.textContent.trim() === ${q(STALE)}`);
  const s = await sectionOf(B);
  const [note] = posted(mark, NOTES);
  check("[1280] pair. tab A saves; tab B is refused with 409 and the server's sentence, and keeps its words", savedA
    && statuses.get(note?.id) === 409 && s.form?.message === STALE && s.form.words === WORDS.tabB, q({ status:
      statuses.get(note?.id), form: s.form }));
  await shot(B, "6a-competing-tab-b-refused-1280", intoView(`${S} form[data-form="event-note"]`, "center"));
  const stored = ledgerFiles(server);
  await B.go(server, PAGE, pageReady(3));
  const s2 = await sectionOf(B);
  check("[1280] pair. after a reload tab B lists A's note and not its own; the ledger holds one new record, A's",
    s2.records.some((r) => r.words === WORDS.tabA) && !s2.records.some((r) => r.words === WORDS.tabB)
    && stored.length === count + 1 && stored.at(-1).text === WORDS.tabA, q({ stored: stored.length - count }));
  await shot(B, "6b-competing-tab-b-after-reload-1280", intoView(S));
  await B.close();
}

// ---------------------------------------------------------------- the run and its record

let A = null;
try {
  console.log(`Source (read only): ${source}\nRecord folder: ${out}`);
  check("the committed event files are clean in this checkout", checkout.eventClean, q(checkout));
  const desktop = await startServer("served-1280");
  A = await startBrowser(join(out, "chrome-profile"));
  const session = await read(desktop, "/api/session");
  check("the review server runs in the local-operator mode", session.mode === "local-operator", q(session.mode));
  await path(desktop, A, DESKTOP.width);
  await competing(desktop, A);
  const phone = await startServer("served-390");
  await path(phone, A, PHONE.width);
  await A.width(DESKTOP);
} catch (error) {
  if (error instanceof Stop) stopped = error.message;
  check("the replay ran to completion", false, error?.stack ?? String(error));
} finally {
  step = "throughout";
  const outside = requests.filter((r) => !bases.some((base) => r.url.startsWith(base)) && !r.url.startsWith("data:")
    && r.url !== "about:blank");
  check("every request was local", outside.length === 0, q(outside.slice(0, 3)));
  const writes = requests.filter((r) => r.method !== "GET");
  const eventWrite = (url) => bases.some((base) => url === `${base}${NOTES}` || url === `${base}${CLOSINGS}`);
  check("the only POSTs went to the event's notes and closings", writes.every((r) => r.method === "POST"
    && eventWrite(r.url)), q(writes.map((r) => `${r.method} ${r.url}`)));
  const expected = (e) => eventWrite(e.url) && /status of 409/.test(e.text);
  const unexpected = errors.filter((e) => !expected(e));
  check("no console error but the refusal the competing pair made", unexpected.length === 0, q(errors));
  check("the only dialogs were leave-page questions", dialogs.every((d) => d.type === "beforeunload"), q(dialogs));
  for (const server of servers) {
    check(`${server.name}: the follow-ups and release-rounds folders are byte-identical before and after`,
      same(server.others(), server.before), q({ before: server.before, after: server.others() }));
  }
  if (A) await A.close().catch(() => {});
  for (const child of children) { try { child.kill(); } catch { /* gone */ } }
  await sleep(800);
  try { rmSync(join(out, "chrome-profile"), { recursive: true, force: true, maxRetries: 5 }); } catch (error) {
    console.log(`NOTE  the Chrome profile was not removed: ${error.message}`);
  }

  // The copies against the source, and the source before and after.
  const sourceAfter = inventory(source);
  writeFileSync(join(out, "source-after.json"), `${JSON.stringify(sourceAfter, null, 1)}\n`);
  const names = [...new Set([...Object.keys(sourceBefore), ...Object.keys(sourceAfter)])].sort();
  const differs = names.filter((name) => !same(sourceBefore[name], sourceAfter[name]));
  check(`the source's ${Object.keys(sourceBefore).length} files are identical before and after (SHA-256, size, mtime)`,
    differs.length === 0, q(differs));
  const leftOut = (server) => new Set(server.stage.left_out.map((one) => one.path));
  const copies = servers.map((server) => ({ server: server.name, asOf: server.stage.as_of,
    files: Object.entries(sourceBefore).filter(([name]) => !leftOut(server).has(name)).map(([name, entry]) => {
      const copy = join(server.folder, ...name.split("/"));
      const digest = existsSync(copy) ? sha(copy) : null;
      return { path: name, source: entry.sha256, copy: digest, staged: server.stage.copies.find((one) => one.path === name)
        ?.sha256 ?? null };
    }),
    leftOut: server.stage.left_out.map((one) => ({ ...one, source: sourceBefore[one.path]?.sha256 ?? null,
      served: existsSync(join(server.folder, ...one.path.split("/"))) })) }));
  for (const one of copies) {
    check(`${one.server}: every copy has its source's SHA-256, at staging and at the end`, one.files.every((file) =>
      file.copy === file.source && file.staged === file.source), q(one.files.filter((file) => file.copy !== file.source
      || file.staged !== file.source)));
    check(`${one.server}: each snapshot left out (retrieved after ${one.asOf}) is a source file, not served, and listed `
      + "with its source's SHA-256", one.leftOut.every((file) => file.source === file.sha256 && !file.served
      && new Date(file.retrieved_at) > new Date(one.asOf)), q(one.leftOut));
  }
  const ledgers = servers.map((server) => ({ server: server.name, records: ledgerFiles(server).map((record) => ({
    file: record.file, kind: record.record_kind, sequence: record.sequence, saved_at: record.saved_at,
    basis_event: record.basis?.event ?? null, request_id: record.request_id, text: record.text })) }));
  const failed = results.filter((one) => !one.ok);
  const steps = [...new Set(results.map((one) => one.step))].map((name) => ({ name,
    ok: results.filter((one) => one.step === name).every((one) => one.ok),
    checks: results.filter((one) => one.step === name).length }));
  writeFileSync(join(out, "replay-record.json"), `${JSON.stringify({ started: started.toISOString(),
    finished: new Date().toISOString(), source, out, checkout, stopped, steps, results, stages,
    staged: servers.map((server) => ({ server: server.name, same_data: server.stage.same_data, v3: server.stage.v3,
      uncited: server.stage.uncited, content: server.stage.content, staged: server.stage.staged,
      as_of: server.stage.as_of, left_out: server.stage.left_out })), copies, ledgers,
    errors, dialogs,
    posts: requests.filter((r) => r.method === "POST").map((r) => ({ tab: r.tab, url: r.url, status: statuses.get(r.id) ?? null })),
    source_before_after: { files: names.length, differs } }, null, 1)}\n`);

  const lines = [];
  const add = (...more) => lines.push(...more);
  add("Second Order v2: the active manual event's version 1 to version 2, replayed on copies of the stored data",
    `Event: ${EVENT}. Run ${started.toISOString()} to ${new Date().toISOString()}.`,
    `Checkout: ${repo} at ${checkout.head} (${checkout.branch}); committed event files clean: ${checkout.eventClean}.`,
    `Source, only read: ${source} (data/event-inbox/**, data/fuels/snapshots/*.json, data/fuels/weekly/*.json).`,
    `Record folder: ${out}`, "",
    `RESULT: ${results.length - failed.length}/${results.length} checks passed; the source is ${differs.length === 0
      ? "unchanged" : "CHANGED"}.${stopped ? ` STOPPED: ${stopped}` : ""}`, "", "== Each step ==");
  for (const one of steps) add(`${one.ok ? "PASS" : "FAIL"}  ${one.name} (${one.checks} checks)`);
  add("", "== Every check ==");
  for (const one of results) add(`${one.ok ? "PASS" : "FAIL"}  ${one.name}${one.ok ? "" : `  (${one.detail})`}`);
  add("", "== manual_event_view.check on the copy at each stage ==");
  for (const one of stages) {
    add(`${one.label} (${one.server}): complete=${one.complete}, refusals ${q(one.refusals)}`);
    for (const version of one.versions) {
      add(`  v${version.version} ${version.sha256}: ${version.changes.length === 0 ? "changes []"
        : version.changes.map((change) => `${change.reason} on ${change.on} (${change.what})`).join("; ")}`);
    }
  }
  add("", "== What was staged (tests/event_follow_replay.py, stage.json of each root) ==");
  for (const server of servers) {
    add(`${server.name}:`, `  content/events/${EVENT}/: ${Object.entries(server.stage.content).map(([name, digest]) =>
      `${name} ${digest}`).join(", ")}`);
    for (const [name, digest] of Object.entries(server.stage.staged)) add(`  staged/${name} ${digest}`);
    for (const [kind, one] of Object.entries(server.stage.same_data)) {
      add(`  same data, ${kind}: ${one.cited} retrieved ${one.retrieved_at[0]} -> ${one.again} retrieved ${one.retrieved_at[1]}`);
    }
    add(`  v3: canonical SHA-256 ${server.stage.v3.sha256}, published_on ${server.stage.v3.published_on}`);
    for (const [kind, one] of Object.entries(server.stage.uncited)) {
      add(`  uncited, ${kind}: ${one.cited} retrieved ${one.retrieved_at[0]} -> ${one.again} retrieved `
        + `${one.retrieved_at[1]}; ${one.series} added ${q(one.added[one.series])} (SYNTHETIC: its last value repeated)`);
    }
  }
  add("", "== The copies against the source (SHA-256) ==");
  for (const one of copies) {
    add(`${one.server}: ${one.files.filter((file) => file.copy === file.source && file.staged === file.source).length} of `
      + `${one.files.length} copies equal their source at staging and at the end`);
    for (const file of one.files) {
      add(`  ${file.copy === file.source && file.staged === file.source ? "same" : "DIFF"}  ${file.source}  ${file.path}`);
    }
    add(`  as_of ${one.asOf}; left out (retrieved later, not copied): ${one.leftOut.length === 0 ? "none" : ""}`);
    for (const file of one.leftOut) {
      add(`    ${file.served ? "SERVED" : "not served"}  ${file.sha256}  ${file.path}  retrieved ${file.retrieved_at}`);
    }
  }
  add("", "== The source before and after (SHA-256, bytes, mtime) ==",
    `${names.length} files; ${differs.length === 0 ? "identical before and after" : `DIFFERENT: ${differs.join(", ")}`}`);
  for (const name of names) {
    const before = sourceBefore[name];
    const after = sourceAfter[name];
    add(`  ${same(before, after) ? "same" : "DIFF"}  ${before?.sha256 ?? "-"}  ${before?.bytes ?? "-"}  ${before?.mtime ?? "-"}`
      + `  ${name}${same(before, after) ? "" : `  after: ${q(after ?? null)}`}`);
  }
  add("", "== The event ledgers (event-follow-ups/ below each root) ==");
  for (const one of ledgers) {
    add(`${one.server}: ${one.records.length} records`);
    for (const record of one.records) {
      add(`  ${record.file} ${record.kind} #${record.sequence} saved ${record.saved_at}`,
        `    basis.event ${q(record.basis_event)}`, `    request_id ${record.request_id}`, `    text ${q(record.text)}`);
    }
  }
  add("", "== Requests, console errors and dialogs ==",
    `POSTs: ${requests.filter((r) => r.method === "POST").map((r) => `${new URL(r.url).pathname} ${statuses.get(r.id) ?? "?"}`)
      .join("; ")}`, `Console errors: ${q(errors)}`, `Dialogs: ${q(dialogs)}`,
    `Screenshots: ${shots} (${existsSync(shots) ? readdirSync(shots).length : 0} files)`, "");
  writeFileSync(join(out, "replay-summary.txt"), lines.join("\n"));
  console.log(`Record folder: ${out}`);
  console.log(`${results.length - failed.length}/${results.length} passed`);
  process.exit(failed.length ? 1 : 0);
}
