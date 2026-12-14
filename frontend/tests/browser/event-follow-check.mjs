// Browser check of the manual fuels event's step 2, Follow and Reopen
// (docs/superpowers/specs/2026-11-19-fuels-manual-event-tracking-design.md (private; not in the public repository)
// section 8; plan
// docs/superpowers/plans/2026-12-02-fuels-manual-event-step-2.md (private; not in the public repository),
// Task 7), in headless Chrome at 1280 and 390 px against
// tests/review_browser_server.py --home-world synthetic --fuels synthetic --fuels-weekly synthetic --manual-events
// synthetic --event-follow synthetic, in the local-operator mode round-check.mjs saves in (no accounts, no sign-in).
// The world (tests/event_follow_review.py) holds the Events home's SYNTHETIC event with version 1 only; the check moves
// the staged files into the server's folders at the marked points, and the server reads them on its next request:
// version 2 (a new observation), an identical refresh (the same observations retrieved one day later), snapshots of
// series the event does not cite and version 3 (an explanation added, no update). Its numbered steps are the plan's: 1
// Follow on version 1, 2 Close from My tracking, 3 "Updated after you closed it" once version 2 is in, 4 Reopen at the
// note form, 5 a closing on version 2 and an identical refresh that lists nothing, 5b prices and a weekly series the
// event does not cite, a day and a week later, which raise nothing (Task 10), 6 an earlier version offers no form, 7 a
// version committed between loading and saving (the event page's note, and Close… in My tracking with its Close… again:
// F1), with the words the server refused kept in the tab through a reload and Reload and put back on the version then
// on screen, a note's and a closing's, and a note form's words never sent kept by Reload (first a refusal whose words
// are discarded; Task 9), 8 two tabs saving at once, 8b Close…'s words never sent when another tab closes the thread,
// kept and shown until a note reopens it, and a leave with words not kept that asks once, 9 a lost reply settled by its
// request id (F2), 10 the phone at 390 px on a second server, 11 requests, errors and the other ledgers. Every owner
// text is a marked test value without a digit; the event ledger is event-follow-ups/ below each server's root, which
// the check reads to compare the stored records. The tabs are event-follow-tabs.mjs's, the page readers
// event-follow-pages.mjs's.
// Screenshots event-follow-<step>-<width>.png go to SECOND_ORDER_EVENT_FOLLOW_SCREENS, or else to a new folder under
// the system's temporary folder, named at the end of the run; they are not a check.
//
//   cd frontend; npm run build; npm run test:browser:event-follow
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { isDeepStrictEqual } from "node:util";
import {
  closeOf, closeWith, EVENT, FEED_ROW, feedPlace, HOME, keptOf, openFolds, openNote, openStrip, pageReady, S, savedNote,
  sectionOf, setValue, TRACK_ROW, trackingOf, writeClosing,
} from "./event-follow-pages.mjs";
import { chromeTabs } from "./event-follow-tabs.mjs";
import { chromePath, freePort, sleep, tree } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");
const screens = process.env.SECOND_ORDER_EVENT_FOLLOW_SCREENS
  ? resolve(process.env.SECOND_ORDER_EVENT_FOLLOW_SCREENS) : mkdtempSync(join(tmpdir(), "second-order-event-follow-shots-"));

const TITLE = "SYNTHETIC: refinery runs and a shift to middle distillates";
const PAGE = `/events/event/${EVENT}`;
const NOTES = `/api/events/manual/${EVENT}/notes`;
const CLOSINGS = `/api/events/manual/${EVENT}/closings`;
const SETTLE = "/api/events/manual/follow-ups/after";
// What a phone's 44 px rule covers: controls and action links; a title link in running text is not one (desk-check.mjs).
const TARGETS = ":is(button, input, select, summary, a[data-reopen], a[data-reload], a[data-open-latest])";
const CHANGED = "The event has another latest version than the one on screen; reload to see it";  // event_follow_ups
const STALE = "The parent is not the latest record; reload to see it";  // follow_ups.STALE
const UPDATED = "Updated 17 Nov 2026 · new observation";  // Version 2's update: the prices retrieved on 17 Nov.
const HELD_WHY = "This closing was opened on version 2; the event's latest version is now 3. Nothing is sent until you "
  + "choose Close… again, on version 3; your words are kept.";
const CLOSED_LINE = /^Closed \d{1,2} [A-Z][a-z]{2} \d{4}\. A note saved here opens it again\.$/;
const WORDS = {  // The owner's words: marked test values without a digit.
  follow: "TEST VALUE: watch whether the coastal runs hold up.", close: "TEST VALUE: closing this follow-up for now.",
  reopen: "TEST VALUE: reopened after the new observation.", closeAgain: "TEST VALUE: closing it on the newer version.",
  open: "TEST VALUE: a note that opens the thread again.", early: "TEST VALUE: words written before the newer version.",
  earlyQuestion: "TEST VALUE: does the explanation change the reading?",
  earlyExpectation: "TEST VALUE: the stocks line stays where it is.",
  closeEarly: "TEST VALUE: closing words written on the earlier version.", tabA: "TEST VALUE: tab A writes first.",
  tabB: "TEST VALUE: tab B writes second.", lost: "TEST VALUE: a note whose reply is lost on the way back.",
  // Six words of the core report's title (manual_event_fakes.HOME_RUNS): the server refuses it (422).
  quoted: "TEST VALUE: synthetic refinery runs stay high at coastal plants.",
  closePage: "TEST VALUE: closing words kept through a reload.",
  reloadNote: "TEST VALUE: a note never sent, kept by Reload.",
  closeUnsent: "TEST VALUE: closing words never sent before another tab closed it.",
  closeD: "TEST VALUE: tab D closes the thread.", stale: "TEST VALUE: a note sent after another tab closed the thread.",
  leave: "TEST VALUE: words left behind without being kept.",
};
const CHECK_BY = "2026-12-11";  // After the review server's day (18 Nov 2026).
const EARLY = { text: WORDS.early, question: WORDS.earlyQuestion, expectation: WORDS.earlyExpectation, checkBy: CHECK_BY };
const BARE = (text) => ({ text, question: "", expectation: "", checkBy: "" });
const RESTORED = (version, choose = "Save") =>
  `Your unsaved words from version ${version} are back. Nothing is saved until you choose ${choose}.`;
const KEPT = (version) => `Your unsaved words from version ${version} are kept in this tab until this page can save them.`;
const NOT_OPEN = "A closing is saved only on an open thread.";
/** One kind's kept slot as eventFollowDraft.ts writes it, in the local-operator mode (no account): `post` is the body
 * of the POST that sent the words, the whole request with its kind and event, or null for words never sent. */
const slot = (kind, version, sha256, post, words) => ({ account: null, version, sha256, words, sent: post === null
  ? null : { record_kind: kind === "note" ? "event_follow_note" : "closing", event_id: EVENT, ...post } });
/** The tab's kept words: the slots given, the other kind empty. */
const keptAs = (slots) => ({ v: 3, event: EVENT, note: null, closing: null, ...slots });
const WORLD = ["--home-world", "synthetic", "--fuels", "synthetic", "--fuels-weekly", "synthetic", "--manual-events",
  "synthetic", "--event-follow", "synthetic"];
const DESKTOP = { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false };
const PHONE = { width: 390, height: 844, deviceScaleFactor: 1, mobile: true };

const root = mkdtempSync(join(tmpdir(), "second-order-event-follow-"));
const children = [];
const results = [];
const q = JSON.stringify;
const same = (a, b) => q(a) === q(b);
const check = (name, ok, detail = "") => {
  results.push(Boolean(ok));
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const requests = [];  // Every request of every tab: {tab, id, method, url, headers, body}.
const statuses = new Map();  // Network request id to the status of its reply.
const errors = [];  // Every page error and error log entry, of every tab.
const dialogs = [];  // Every dialog (accepted), of every tab.
const bases = [];

// ---------------------------------------------------------------- the review server and the files it reads

async function startServer(folder) {
  mkdirSync(folder);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  children.push(spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", folder, "--port", String(port),
    ...WORLD], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] }));
  let started = false;
  for (let i = 0; i < 400 && !started; i++) {
    try { started = (await fetch(`${base}/api/session`)).status < 500; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");
  bases.push(base);
  const others = () => ({ followUps: tree(join(folder, "follow-ups")),
    rounds: tree(join(folder, "research-notes", "release-rounds")) });
  return { base, folder, others, before: others() };
}
const read = async (server, path) => (await fetch(`${server.base}${path}`, { headers: { Accept: "application/json" } })).json();
const eventDir = (server) => join(server.folder, "manual-events", EVENT);
/** Move a staged version (v2, v3) into the event's folder: its file first, then the index that names it. */
function moveVersion(server, which) {
  const from = join(server.folder, "staged", which);
  renameSync(join(from, `${which}.json`), join(eventDir(server), `${which}.json`));
  renameSync(join(from, "index.json"), join(eventDir(server), "index.json"));
}
/** Move staged snapshots (`same-data`, the identical refresh; `uncited`, series the event does not cite) into the price
 * and weekly folders; returns each snapshot id by folder. */
function moveSnapshots(server, which) {
  const moved = {};
  for (const folder of ["fuels-snapshots", "fuels-weekly"]) {
    const from = join(server.folder, "staged", which, folder);
    for (const name of readdirSync(from)) {
      renameSync(join(from, name), join(server.folder, folder, name));
      moved[folder] = name.replace(/\.json$/, "");
    }
  }
  return moved;
}
const ledgerFiles = (server) => {
  const folder = join(server.folder, "event-follow-ups");
  return existsSync(folder) ? readdirSync(folder).filter((name) => /^\d{6}\.json$/.test(name)).sort()
    .map((name) => JSON.parse(readFileSync(join(folder, name), "utf8"))) : [];
};

// Headless Chrome, one socket per tab (event-follow-tabs.mjs): every tab records into the lists above.
const { startBrowser, newTab } = chromeTabs({ requests, statuses, errors, dialogs }, children, DESKTOP);

// ---------------------------------------------------------------- what was sent, and screenshots

const posted =(from, path) => requests.slice(from).filter((r) => r.method === "POST" && new URL(r.url).pathname === path)
  .map((r) => ({ ...r, json: JSON.parse(r.body ?? "null") }));
const originOf = (version, sha256) => ({ id: EVENT, version, sha256 });
/** A stored record's basis.event against the origin a POST sent (the ledger writes its keys sorted). */
const sameOrigin = (a, b) => !!a && !!b && a.id === b.id && a.version === b.version && a.sha256 === b.sha256;

/** A viewport screenshot under a watchdog, after `subject` scrolled what it shows into view; not a check. */
async function shot(t, step, width, subject = "") {
  try {
    await t.front();
    if (subject) await t.evaluate(`(() => { ${subject} })(); true`);
    await sleep(500);
    const picture = await Promise.race([t.send("Page.captureScreenshot", { format: "png" }),
      sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
    writeFileSync(join(screens, `event-follow-${step}-${width}.png`), Buffer.from(picture.data, "base64"));
  } catch (error) { console.log(`NOTE  no screenshot for step ${step} at ${width}: ${error.message}`); }
}
const intoView = (selector, block = "start") => `document.querySelector(${q(selector)})?.scrollIntoView({ block: "${block}" });`;

try {
  mkdirSync(screens, { recursive: true });
  const server = await startServer(join(root, "served"));
  const A = await startBrowser(join(root, "chrome"));
  const session = await read(server, "/api/session");
  const accounts = session.mode === "accounts";
  check("the server runs in the local-operator mode round-check.mjs saves in", session.mode === "local-operator",
    q(session.mode));
  const v1 = await read(server, `/api/events/manual/${EVENT}`);
  check("the world starts with version 1 only, and no event follow-up is stored",
    v1.version === 1 && v1.latest === 1 && ledgerFiles(server).length === 0, q({ version: v1.version, latest: v1.latest }));

  // 1. The event page: not followed; Follow… opens the form on version 1; the note is saved on version 1.
  await A.go(server, PAGE, pageReady(1));
  const s1 = await sectionOf(A);
  check("1. the event page says \"You do not follow this event.\" and offers Follow…", s1.offer === "write"
    && s1.thread === "none" && s1.line === "You do not follow this event." && same(s1.openers, ["follow:Follow…"])
    && !s1.close, q(s1));
  let mark = requests.length;
  await A.click(`${S} button[data-open-form="follow"]`);
  await A.waitFor(`document.activeElement?.matches(${q(`${S} textarea[data-field="text"]`)}) ?? false`);
  const f1 = (await sectionOf(A)).form;
  check("1. Follow… opens \"Follow with a note\" on version 1 with the note field focused", f1?.heading === "Follow with a note"
    && f1.once === "Saved once, on version 1, with this server's time." && f1.focused && f1.save === "Save the note", q(f1));
  await A.type(WORDS.follow);
  await A.click(`${S} button[data-save]`);
  const saved1 = await A.waitFor(savedNote(WORDS.follow));
  const s1b = await sectionOf(A);
  check("1. saved: \"Saved on version 1\", the thread open since today with one note, and \"Saved.\"", saved1
    && same(s1b.records.map((r) => r.version), ["Saved on version 1"]) && s1b.thread === "open"
    && s1b.line === "You follow this event since 18 Nov 2026 · 1 note" && s1b.saved === "Saved.", q(s1b));
  const [note1] = posted(mark, NOTES);
  const stored1 = ledgerFiles(server);
  check("1. one POST, its origin the page's read of version 1 and a request id of 32 hexadecimal characters; the "
    + "stored record holds both", posted(mark, NOTES).length === 1 && same(note1.json.origin, originOf(1, v1.sha256))
    && /^[0-9a-f]{32}$/.test(note1.json.request_id) && stored1.length === 1
    && stored1[0].request_id === note1.json.request_id && sameOrigin(stored1[0].basis.event, note1.json.origin),
  q(note1?.json));
  await shot(A, 1, 1280, intoView(S));

  await A.go(server, PAGE + "?case=1&version=1", '!!document.querySelector("[data-evidence-at-save]")');
  check("1. the event case shows the saved note bound to its own version",
    await A.evaluate(`document.querySelector("[data-case-tracking]")?.textContent.includes(${q(WORDS.follow)})`));
  await A.click("[data-evidence-at-save]");
  check("1. the evidence test uses the exact save time and hides the private note",
    await A.waitFor(`document.querySelector("[data-case-cut]")?.value === ${q(stored1[0].saved_at)}`)
    && !await A.evaluate('!!document.querySelector("[data-case-tracking]")') && ledgerFiles(server).length === 1);

  // 2. Home: the thread is in All open follow-ups; Close… with words closes it on version 1; no Updated group.
  await A.go(server, "/", HOME);
  await openFolds(A);
  const t2 = await trackingOf(A);
  check("2. Home lists the thread in All open follow-ups, saved on version 1, with Close…", t2.open?.basis
    === "Saved on version 1 · no verified update since" && t2.open.close && t2.group === null, q(t2));
  const drawn2 = (await read(server, "/api/desk")).follow_ups.events.threads[0].event;
  mark = requests.length;
  await closeWith(A, TRACK_ROW, WORDS.close);
  const closed2 = await A.waitFor(`!!document.querySelector("#desk-tracking [data-closing-saved]")
    && !document.querySelector(${q(TRACK_ROW)})`);
  await openFolds(A);
  const t2b = await trackingOf(A);
  const [close2] = posted(mark, CLOSINGS);
  check("2. closed with its words: \"Closed on version 1\" under Closed follow-ups, no open row, no Updated group",
    closed2 && same(t2b.closed, ["Closed on version 1"]) && t2b.open === null && t2b.group === null, q(t2b));
  check("2. the closing's origin is the version and SHA-256 the row was drawn with (version 1)",
    posted(mark, CLOSINGS).length === 1 && same(close2.json.origin, originOf(drawn2.version, drawn2.sha256))
    && drawn2.version === 1 && drawn2.sha256 === v1.sha256, q(close2?.json.origin));
  await shot(A, 2, 1280, intoView("#desk-tracking"));

  // 3. Version 2 moves in: Home lists the event under "Updated after you closed it", with its line and Reopen.
  moveVersion(server, "v2");
  const v2 = await read(server, `/api/events/manual/${EVENT}`);
  await A.go(server, "/", HOME);
  const t3 = await trackingOf(A);
  const row3 = await feedPlace(A);
  check("3. version 2 is in, and its update is a new observation", v2.version === 2 && v2.update?.reason
    === "new_observation", q(v2.update));
  check("3. Home: the group \"Updated after you closed it\" above Due, with the event, its line and Reopen",
    t3.group?.name === "Updated after you closed it" && t3.group.above && t3.updated.length === 1
    && same(t3.updated[0], { key: `event:${EVENT}`, title: TITLE, href: PAGE, line: UPDATED, reopen: "Reopen",
      reopenHref: `${PAGE}#reopen` }), q(t3));
  check("3. the line's words are the feed row's Updated words", row3.tag === UPDATED, q(row3));
  await shot(A, 3, 1280, intoView("#desk-tracking"));

  // 4. Reopen: the event page with the note field focused under "Reopen with a note"; the note reopens the thread.
  await A.click("#desk-tracking a[data-reopen]");
  await A.waitFor(`${pageReady(2)} && !!document.querySelector(${q(`${S} form[data-form-kind="reopen"]`)})
    && document.activeElement?.matches(${q(`${S} textarea[data-field="text"]`)})`);
  await sleep(300);
  const s4 = await sectionOf(A);
  check("4. Reopen opens the event page at #reopen: \"Reopen with a note\" on version 2, the note field focused and in "
    + "view", (await A.evaluate("location.pathname + location.hash")) === `${PAGE}#reopen` && s4.form?.kind === "reopen"
    && s4.form.heading === "Reopen with a note" && s4.form.save === "Save the note and reopen"
    && s4.form.once === "Saved once, on version 2, with this server's time." && s4.form.focused && s4.form.inView
    && s4.updatedAfter === `Updated after you closed it: ${UPDATED}`, q(s4));
  await shot(A, 4, 1280, intoView(`${S} form[data-form="event-note"]`, "center"));
  mark = requests.length;
  await A.type(WORDS.reopen);
  await A.click(`${S} button[data-save]`);
  const saved4 = await A.waitFor(savedNote(WORDS.reopen));
  const s4b = await sectionOf(A);
  const [note4] = posted(mark, NOTES);
  check("4. saved on version 2: the thread open again, with two notes", saved4 && s4b.thread === "open"
    && s4b.line === "You follow this event since 18 Nov 2026 · 2 notes" && s4b.records.at(-1)?.version
    === "Saved on version 2" && same(note4?.json.origin, originOf(2, v2.sha256)), q({ s4b, origin: note4?.json.origin }));
  await A.go(server, "/", HOME);
  await openFolds(A);
  const t4 = await trackingOf(A);
  check("4. Home: no Updated group; the thread open on version 2; no Basis changed row", t4.group === null
    && t4.updated.length === 0 && t4.open?.basis === "Saved on version 2 · no verified update since" && !t4.basisChanged, q(t4));

  // 5. A closing on version 2, then an identical refresh: nothing is listed, and the feed row stays as it was.
  await A.go(server, PAGE, pageReady(2));
  mark = requests.length;
  await closeWith(A, S, WORDS.closeAgain);
  await A.waitFor(`document.querySelector(${q(S)})?.dataset.threadState === "closed"`);
  const s5 = await sectionOf(A);
  const [close5] = posted(mark, CLOSINGS);
  check("5. closed on the page, on version 2", CLOSED_LINE.test(s5.line ?? "") && s5.records.at(-1)?.version
    === "Closed on version 2" && same(close5?.json.origin, originOf(2, v2.sha256)), q({ s5, origin: close5?.json.origin }));
  await A.go(server, "/", HOME);
  const before5 = { row: await feedPlace(A), tracking: await trackingOf(A) };
  const desk5 = await read(server, "/api/desk");
  const item5 = desk5.news.items.findIndex((item) => item.id === `event:${EVENT}`);
  check("5. a closing on the version that carries the update lists nothing", before5.tracking.group === null
    && before5.row.at >= 0, q(before5));
  const moved = moveSnapshots(server, "same-data");
  const fuels5 = await read(server, "/api/fuels");
  const weekly5 = await read(server, "/api/fuels/weekly");
  check("5. the server holds the identical refresh: the newest price snapshot and a weekly snapshot, new ids",
    fuels5.snapshot?.id === moved["fuels-snapshots"] && q(weekly5).includes(moved["fuels-weekly"]), q(moved));
  await A.go(server, "/", HOME);
  await openFolds(A);
  const after5 = { row: await feedPlace(A), tracking: await trackingOf(A) };
  const desk5b = await read(server, "/api/desk");
  check("5. after the refresh: no Updated group, the thread still closed", after5.tracking.group === null
    && after5.tracking.updated.length === 0 && after5.tracking.open === null, q(after5.tracking));
  check("5. the event row keeps its Updated words and its place in the feed", same(after5.row, before5.row)
    && desk5b.news.items.findIndex((item) => item.id === `event:${EVENT}`) === item5
    && same(desk5b.news.items[item5]?.update, desk5.news.items[item5]?.update), q({ before: before5.row, after: after5.row }));
  await shot(A, 5, 1280, `${intoView(FEED_ROW, "center")}`);
  await A.go(server, PAGE, pageReady(2));
  const page5 = await A.evaluate(`({ hint: !!document.querySelector("[data-newer-held]"),
    text: document.querySelector("article.me-page").textContent.includes("Newer data is held") })`);
  const s5b = await sectionOf(A);
  check("5. the event page has no \"Newer data is held\", and the thread no update after its closing", !page5.hint
    && !page5.text && s5b.thread === "closed" && s5b.updatedAfter === null && CLOSED_LINE.test(s5b.line ?? ""), q({ page5, s5b }));

  // 5b. Series the event does not cite (Task 10): every price but diesel a weekday later and crude oil input a week
  // later. Nothing is listed, the event's row and the feed row stay as they were, and the page says nothing newer.
  const uncited = moveSnapshots(server, "uncited");
  const fuels5b = await read(server, "/api/fuels");
  const weekly5b = await read(server, "/api/fuels/weekly");
  check("5b. the server holds the uncited snapshots: the newest price snapshot and a weekly snapshot, new ids",
    fuels5b.snapshot?.id === uncited["fuels-snapshots"] && q(weekly5b).includes(uncited["fuels-weekly"]), q(uncited));
  await A.go(server, "/", HOME);
  await openFolds(A);
  const after5b = { row: await feedPlace(A), tracking: await trackingOf(A) };
  const desk5c = await read(server, "/api/desk");
  const thread5b = desk5c.follow_ups.events.threads.find((one) => one.id === EVENT);
  check("5b. My tracking as it was: no Updated group, no new line on the event's row, the thread still closed",
    same(after5b.tracking, after5.tracking) && after5b.tracking.group === null && thread5b?.state === "closed"
    && thread5b.line === null && thread5b.since.length === 0 && thread5b.marks.length === 0,
  q({ tracking: after5b.tracking, thread: thread5b }));
  check("5b. the event row keeps its Updated words and its place in the feed", same(after5b.row, after5.row)
    && desk5c.news.items.findIndex((item) => item.id === `event:${EVENT}`) === item5
    && same(desk5c.news.items[item5]?.update, desk5.news.items[item5]?.update), q({ before: after5.row, after: after5b.row }));
  await shot(A, "5b", 1280, intoView(FEED_ROW, "center"));
  await A.go(server, PAGE, pageReady(2));
  const page5c = await A.evaluate(`({ hint: !!document.querySelector("[data-newer-held]"),
    text: document.querySelector("article.me-page").textContent.includes("Newer data is held") })`);
  const v2b = await read(server, `/api/events/manual/${EVENT}`);
  check("5b. the event page has no \"Newer data is held\"; version 2's update and changes are as they were", !page5c.hint
    && !page5c.text && v2b.newer_held?.length === 0 && same(v2b.update, v2.update) && same(v2b.changes, v2.changes),
  q({ page5c, newer_held: v2b.newer_held }));

  // 6. An earlier version: the records, "Notes and closings are saved on the latest version", and no form.
  await A.go(server, `${PAGE}?version=1`, pageReady(1));
  const s6 = await sectionOf(A);
  check("6. on ?version=1: the line, Open version 2, the records, and no form or button", s6.offer === "older"
    && s6.latestOnly === "Notes and closings are saved on the latest version." && same(s6.openLatest,
    { text: "Open version 2", href: PAGE }) && s6.forms === 0 && s6.buttons === 0 && s6.records.length === 4, q(s6));
  await shot(A, 6, 1280, intoView(S));

  // 7. Words the server refused stay in the tab (Task 9). A note repeating six words of a report is refused (422); a
  // reload asks nothing for its kept words and puts them back into "Reopen with a note"; "Discard these words" drops
  // them, and the next reload leaves the form empty.
  await A.go(server, PAGE, pageReady(2));
  mark = requests.length;
  await openNote(A, "add", WORDS.quoted);
  await A.click(`${S} button[data-save]`);
  await A.waitFor(`!!document.querySelector(${q(`${S} [data-note-message]`)})`);
  const [quoted7] = posted(mark, NOTES);
  const kept7 = await keptOf(A);
  check("7. a note the server refuses (422) keeps its words in this tab, with the version and SHA-256 they were "
    + "written on and the whole request sent", statuses.get(quoted7?.id) === 422 && isDeepStrictEqual(kept7,
    keptAs({ note: slot("note", 2, v2.sha256, quoted7.json, BARE(WORDS.quoted)) })), q(kept7));
  let asked = dialogs.length;
  await A.go(server, PAGE, `${pageReady(2)} && !!document.querySelector(${q(`${S} [data-restored-line]`)})`);
  const r7 = await sectionOf(A);
  check("7. a reload asks nothing for kept words and takes them back into \"Reopen with a note\" on version 2, with the "
    + "restored line", dialogs.length === asked && r7.form?.kind === "reopen" && r7.form.words === WORDS.quoted
    && r7.restored === RESTORED(2) && r7.form.once === "Saved once, on version 2, with this server's time."
    && r7.discard && await keptOf(A) === null, q({ r7, dialogs: dialogs.length - asked }));
  await A.click(`${S} button[data-discard-words]`);
  await A.waitFor(`!document.querySelector(${q(`${S} form[data-form="event-note"]`)})`);
  await A.go(server, PAGE, pageReady(2));
  const d7 = await sectionOf(A);
  await A.click(`${S} button[data-open-form="add"]`);
  await A.waitFor(`!!document.querySelector(${q(`${S} form[data-form="event-note"]`)})`);
  const e7 = (await sectionOf(A)).form;
  check("7. \"Discard these words\" leaves an empty form on the next reload", dialogs.length === asked && d7.form === null
    && d7.restored === null && await keptOf(A) === null && isDeepStrictEqual(e7?.fields,
    { text: "", question: "", expectation: "", checkBy: "" }), q({ d7, e7 }));

  // A version committed between loading and saving (Review Focus 2, F1). First a note on version 2 opens the thread
  // again, so My tracking lists it with Close…. Then tab A opens "Add a note…" with every field written, tab B loads
  // Home and tab C writes a note it never sends and opens Close… on the event page, all drawn on version 2, and version
  // 3 moves in.
  await A.focus(`${S} textarea[data-field="text"]`);
  await A.type(WORDS.open);
  await A.click(`${S} button[data-save]`);
  const opened7 = await A.waitFor(savedNote(WORDS.open));
  await openNote(A, "add", WORDS.early);
  await A.focus(`${S} textarea[data-field="question"]`);
  await A.type(WORDS.earlyQuestion);
  await A.focus(`${S} textarea[data-field="expectation"]`);
  await A.type(WORDS.earlyExpectation);
  await setValue(A, `${S} input[data-field="check-by"]`, CHECK_BY);
  const f7 = (await sectionOf(A)).form;
  const B = await newTab("B");
  await B.go(server, "/", HOME);
  await openFolds(B);
  const t7 = await trackingOf(B);
  const drawn7 = (await read(server, "/api/desk")).follow_ups.events.threads[0].event;
  check("7. before version 3: the form opened on version 2 (tab A), and Home lists the open thread with Close…, drawn "
    + "on version 2 (tab B)", opened7 && f7?.once === "Saved once, on version 2, with this server's time."
    && isDeepStrictEqual(f7.fields, EARLY) && t7.open?.close && same(drawn7, { version: 2, sha256: v2.sha256 }),
  q({ f7, open: t7.open, drawn7 }));
  const C = await newTab("C");
  await C.go(server, PAGE, pageReady(2));
  await openNote(C, "add", WORDS.reloadNote);
  await closeWith(C, S, WORDS.closePage, false);
  moveVersion(server, "v3");
  const v3 = await read(server, `/api/events/manual/${EVENT}`);
  check("7. version 3 is in: an explanation added, no change counted", v3.version === 3 && v3.changes.length === 0
    && v3.explanations.length === 1, q(v3.changes));
  let count = ledgerFiles(server).length;
  // Tab C confirms its closing, opened on version 2: refused with CHANGED, its words kept in that tab.
  await C.front();
  mark = requests.length;
  await C.click(`${S} button[data-confirm-close]`);
  await C.waitFor(`document.querySelector(${q(S)})?.dataset.offer === "changed"`);
  const [closeC] = posted(mark, CLOSINGS);
  const keptC = await keptOf(C);
  const noteC = (await sectionOf(C)).form;
  check("7. Close… on the event page, opened on version 2, is refused with CHANGED; its words are kept in that tab; the "
    + "note never sent stays on screen, read-only, and is not kept", statuses.get(closeC?.id) === 409
    && same(closeC?.json.origin, originOf(2, v2.sha256)) && isDeepStrictEqual(keptC, keptAs({ closing: slot("closing",
      2, v2.sha256, closeC?.json, { text: WORDS.closePage }) })) && noteC?.words === WORDS.reloadNote && noteC.readOnly,
  q({ keptC, noteC }));
  await A.front();
  mark = requests.length;
  await A.click(`${S} button[data-save]`);
  await A.waitFor(`document.querySelector(${q(`${S} [data-note-message]`)})?.textContent.trim() === ${q(CHANGED)}
    && document.querySelector(${q(S)})?.dataset.offer === "changed"`);
  const s7 = await sectionOf(A);
  const [note7] = posted(mark, NOTES);
  const kept7b = await keptOf(A);
  check("7. the page's save is refused with the server's sentence; the words are kept, read-only, and in this tab with "
    + "version 2; Reload is offered", s7.form?.message === CHANGED && isDeepStrictEqual(s7.form.fields, EARLY)
    && s7.form.readOnly && s7.changed === CHANGED && s7.reload === PAGE && statuses.get(note7?.id) === 409
    && same(note7?.json.origin, originOf(2, v2.sha256)) && ledgerFiles(server).length === count
    && isDeepStrictEqual(kept7b, keptAs({ note: slot("note", 2, v2.sha256, note7?.json, EARLY) })),
  q({ form: s7.form, status: statuses.get(note7?.id), kept: kept7b }));
  await shot(A, 7, 1280, intoView(`${S} form[data-form="event-note"]`, "center"));
  // F1 in My tracking: Close… on the row drawn before version 3 is refused with CHANGED and keeps its words.
  await B.front();
  mark = requests.length;
  await closeWith(B, TRACK_ROW, WORDS.closeEarly);
  await B.waitFor(`!!document.querySelector(${q(`${TRACK_ROW} [data-close-held-why]`)})`);
  const held = await closeOf(B, TRACK_ROW);
  const [close7] = posted(mark, CLOSINGS);
  check("7. Close… on the row is refused with CHANGED: the words kept read-only, the reason, Close… again, nothing to "
    + "send; My tracking keeps nothing in the tab", held.origin === "2" && held.words === WORDS.closeEarly
    && held.readOnly && held.why === HELD_WHY && held.messages.includes(CHANGED) && held.again && !held.confirm
    && !held.submit && statuses.get(close7?.id) === 409 && ledgerFiles(server).length === count
    && await keptOf(B) === null, q(held));
  check("7. that POST's origin is the version and SHA-256 the row was drawn with", posted(mark, CLOSINGS).length === 1
    && same(close7.json.origin, originOf(drawn7.version, drawn7.sha256)), q(close7?.json.origin));
  await shot(B, "7b", 1280, intoView(TRACK_ROW, "center"));
  mark = requests.length;
  await B.click(`${TRACK_ROW} button[data-close-again]`);
  await B.waitFor(`!!document.querySelector(${q(`${TRACK_ROW} [data-event-close="3"]`)})
    && !!document.querySelector(${q(`${TRACK_ROW} form[data-close-form] button[type="submit"]`)})`);
  const again = await closeOf(B, TRACK_ROW);
  await B.click(`${TRACK_ROW} form[data-close-form] button[type="submit"]`);
  await B.waitFor(`!!document.querySelector(${q(`${TRACK_ROW} button[data-confirm-close]`)})`);
  await B.click(`${TRACK_ROW} button[data-confirm-close]`);
  const closed7 = await B.waitFor(`!!document.querySelector("#desk-tracking [data-closing-saved]")`);
  const [close7b] = posted(mark, CLOSINGS);
  const stored7 = ledgerFiles(server);
  check("7. Close… again takes version 3 with the words kept; the next POST names version 3 and its SHA-256, and saves",
    again.origin === "3" && again.words === WORDS.closeEarly && !again.readOnly && closed7
    && same(close7b?.json.origin, originOf(3, v3.sha256)) && stored7.length === count + 1
    && stored7.at(-1).request_id === close7b.json.request_id && sameOrigin(stored7.at(-1).basis.event, close7b.json.origin),
  q({ again, origin: close7b?.json.origin }));
  // Tab A: Reload asks nothing for the kept words and puts them back into the form, which names version 3; Save sends
  // them once, with version 3 as the origin (F1); after "saved" a reload brings nothing back.
  await A.front();
  asked = dialogs.length;
  await A.click(`${S} a[data-reload]`);
  await A.waitFor(`${pageReady(3)} && !!document.querySelector(${q(`${S} [data-restored-line]`)})`);
  await sleep(250);
  const r7b = await sectionOf(A);
  check("7. Reload asks nothing; the form is open with the same words in every field and the restored line, and names "
    + "version 3 (\"Reopen with a note\": tab B closed the thread); the words are taken from the tab",
  dialogs.length === asked && r7b.form?.kind === "reopen" && r7b.form.heading === "Reopen with a note"
    && isDeepStrictEqual(r7b.form.fields, EARLY) && !r7b.form.readOnly && r7b.restored === RESTORED(2) && r7b.discard
    && r7b.form.once === "Saved once, on version 3, with this server's time." && await keptOf(A) === null,
  q({ r7b, dialogs: dialogs.length - asked }));
  await shot(A, "7c", 1280, intoView(`${S} form[data-form="event-note"]`, "center"));
  mark = requests.length;
  await A.click(`${S} button[data-save]`);
  const saved7 = await A.waitFor(savedNote(WORDS.early));
  const sent7 = posted(mark, NOTES);
  const stored7b = ledgerFiles(server).at(-1);
  check("7. Save sends one POST whose origin is version 3's, with every field, and the note is saved on version 3",
    saved7 && sent7.length === 1 && same(sent7[0].json.origin, originOf(3, v3.sha256)) && isDeepStrictEqual(
      [sent7[0].json.text, sent7[0].json.question, sent7[0].json.expectation, sent7[0].json.check_by],
      [WORDS.early, WORDS.earlyQuestion, WORDS.earlyExpectation, CHECK_BY])
    && (await sectionOf(A)).records.at(-1)?.version === "Saved on version 3" && stored7b.request_id
    === sent7[0].json.request_id && sameOrigin(stored7b.basis.event, sent7[0].json.origin), q(sent7.map((r) => r.json)));
  await A.go(server, PAGE, pageReady(3));
  const after7 = await sectionOf(A);
  check("7. after \"saved\", a reload shows no restored words", after7.restored === null && after7.form === null
    && !after7.discard && await keptOf(A) === null, q(after7));
  // Tab C: Reload keeps the note never sent and asks nothing; the note is back in its form and the kept closing in
  // Close…, both on version 3 (the thread is open again); "Yes, close it" sends version 3's origin and saves.
  await C.front();
  asked = dialogs.length;
  await C.click(`${S} a[data-reload]`);
  await C.waitFor(`${pageReady(3)} && !!document.querySelector(${q(`${S} [data-event-close="3"] textarea`)})`);
  const c7 = { ...await closeOf(C, S), line: await C.text(`${S} [data-restored-closing] [data-restored-line]`),
    kept: await keptOf(C) };
  const n7 = (await sectionOf(C)).form;
  check("7. Reload kept the note C never sent: no question, and it is back in its form, editable, on version 3, with the "
    + "restored line", dialogs.length === asked && n7?.kind === "add" && isDeepStrictEqual(n7.fields,
    BARE(WORDS.reloadNote)) && !n7.readOnly && n7.restored === RESTORED(2)
    && n7.once === "Saved once, on version 3, with this server's time.", q({ n7, dialogs: dialogs.length - asked }));
  mark = requests.length;
  await C.click(`${S} form[data-close-form] button[type="submit"]`);
  await C.waitFor(`!!document.querySelector(${q(`${S} button[data-confirm-close]`)})`);
  await C.click(`${S} button[data-confirm-close]`);
  const closedC = await C.waitFor(`document.querySelector(${q(S)})?.dataset.threadState === "closed"`);
  const [closeC2] = posted(mark, CLOSINGS);
  check("7. Reload asks nothing; the kept closing is back in Close… on version 3 with its line; \"Yes, close it\" sends "
    + "version 3's origin and saves", dialogs.length === asked && c7.origin === "3" && c7.words === WORDS.closePage
    && !c7.readOnly && c7.line === RESTORED(2, "Yes, close it") && c7.kept === null && closedC
    && posted(mark, CLOSINGS).length === 1 && same(closeC2?.json.origin, originOf(3, v3.sha256))
    && ledgerFiles(server).at(-1).request_id === closeC2?.json.request_id && await keptOf(C) === null, q(c7));
  await C.click(`${S} form[data-form="event-note"] button[data-discard-words]`);  // C's note is not sent.
  await C.waitFor(`!document.querySelector(${q(`${S} form[data-form="event-note"]`)})`);
  await C.close();

  // 8. Two competing saves: two tabs on the same thread, each with "Add a note…" open. One record is written.
  await A.go(server, PAGE, pageReady(3));
  await openNote(A, "add", WORDS.tabA);
  await B.front();
  await B.go(server, PAGE, pageReady(3));
  await openNote(B, "add", WORDS.tabB);
  count = ledgerFiles(server).length;
  await A.front();
  await A.click(`${S} button[data-save]`);
  const savedA = await A.waitFor(savedNote(WORDS.tabA));
  await B.front();
  mark = requests.length;
  await B.click(`${S} button[data-save]`);
  await B.waitFor(`document.querySelector(${q(`${S} [data-note-message]`)})?.textContent.trim() === ${q(STALE)}`);
  const s8 = await sectionOf(B);
  const [note8] = posted(mark, NOTES);
  check("8. tab A saves; tab B's save is refused (409, the server's sentence) and keeps its words", savedA
    && statuses.get(note8?.id) === 409 && s8.form?.message === STALE && s8.form.words === WORDS.tabB, q(s8.form));
  await shot(B, 8, 1280, intoView(`${S} form[data-form="event-note"]`, "center"));
  await B.go(server, PAGE, pageReady(3));
  const s8b = await sectionOf(B);
  const stored8 = ledgerFiles(server);
  check("8. after a reload tab B lists A's note, and the ledger holds one new record", s8b.records.some((r) => r.words
    === WORDS.tabA) && !s8b.records.some((r) => r.words === WORDS.tabB) && stored8.length === count + 1
    && stored8.at(-1).text === WORDS.tabA, q({ records: s8b.records.length, stored: stored8.length - count }));
  await B.close();

  // 8b. Close…'s words when another tab closes the thread (I2), modelled on step 8: tab A writes closing words it never
  // sends and a note; tab D closes the thread; A's note is refused (409, the parent is no longer the latest) and the
  // read after it shows the thread closed. Close… is gone; its words are kept in the tab, never sent, and shown read-only
  // with the reason. A reload asks nothing and shows them again; a note that reopens the thread puts them back into
  // Close…. Then the leave question's positive control (M2): words typed and not kept ask exactly once.
  await A.front();
  await A.go(server, PAGE, pageReady(3));
  await writeClosing(A, S, WORDS.closeUnsent);
  await openNote(A, "add", WORDS.stale);
  const D = await newTab("D");
  await D.go(server, PAGE, pageReady(3));
  await closeWith(D, S, WORDS.closeD);
  const closedD = await D.waitFor(`document.querySelector(${q(S)})?.dataset.threadState === "closed"`);
  await D.close();
  await A.front();
  mark = requests.length;
  await A.click(`${S} button[data-save]`);
  await A.waitFor(`!!document.querySelector(${q(`${S} [data-kept-words="closing"]`)})`);
  const s8c = await sectionOf(A);
  const [note8c] = posted(mark, NOTES);
  const kept8c = await keptOf(A);
  const unsent8c = slot("closing", 3, v3.sha256, null, { text: WORDS.closeUnsent });
  check("8b. tab D closes the thread; tab A's note is refused (409) and the read after it shows the thread closed: "
    + "Close… is gone, its words shown read-only with the reason, and kept in the tab as never sent beside the note's",
  closedD && statuses.get(note8c?.id) === 409 && s8c.thread === "closed" && !s8c.closeForm && same(s8c.keptWords,
    [{ kind: "closing", line: KEPT(3), why: NOT_OPEN, fields: { closing: { value: WORDS.closeUnsent, readOnly: true } },
      discard: true }]) && s8c.form?.words === WORDS.stale && isDeepStrictEqual(kept8c, keptAs({ closing: unsent8c,
    note: slot("note", 3, v3.sha256, note8c?.json, BARE(WORDS.stale)) })), q({ s8c, kept8c }));
  await shot(A, "8b", 1280, intoView(`${S} [data-kept-words="closing"]`, "center"));
  asked = dialogs.length;
  await A.go(server, PAGE, `${pageReady(3)} && !!document.querySelector(${q(`${S} [data-kept-words="closing"]`)})`);
  const r8c = await sectionOf(A);
  check("8b. a reload asks nothing: the closing's words are shown and kept again, the note is back in \"Reopen with a "
    + "note\"", dialogs.length === asked && same(r8c.keptWords.map((k) => [k.kind, k.line, k.why]),
    [["closing", KEPT(3), NOT_OPEN]]) && r8c.form?.kind === "reopen" && r8c.form.words === WORDS.stale
    && isDeepStrictEqual(await keptOf(A), keptAs({ closing: unsent8c })), q({ r8c, dialogs: dialogs.length - asked }));
  mark = requests.length;
  await A.click(`${S} button[data-save]`);
  await A.waitFor(`${savedNote(WORDS.stale)} && !!document.querySelector(${q(`${S} [data-event-close] textarea`)})`);
  const c8c = { ...await closeOf(A, S), line: await A.text(`${S} [data-restored-closing] [data-restored-line]`),
    kept: await keptOf(A), shown: (await sectionOf(A)).keptWords };
  check("8b. the note reopens the thread (one POST, saved); the closing's words go back into Close…, editable, on "
    + "version 3, with the restored line, and are no longer kept", posted(mark, NOTES).length === 1
    && statuses.get(posted(mark, NOTES)[0]?.id) === 201 && c8c.origin === "3" && c8c.words === WORDS.closeUnsent
    && !c8c.readOnly && c8c.line === RESTORED(3, "Yes, close it") && c8c.kept === null && c8c.shown.length === 0, q(c8c));
  await A.click(`${S} [data-restored-closing] button[data-discard-words]`);
  await A.waitFor(`!document.querySelector(${q(`${S} form[data-close-form]`)})`);
  await openNote(A, "add", WORDS.leave);
  asked = dialogs.length;
  await A.go(server, PAGE, `${pageReady(3)} && !document.querySelector(${q(`${S} form[data-form="event-note"]`)})`);
  const left = dialogs.slice(asked);
  check("8b. Discard these words empties Close…; a note's words that are not kept ask exactly once as the page is left "
    + "(beforeunload), and nothing comes back", same(left.map((d) => [d.tab, d.type]), [["A", "beforeunload"]])
    && await keptOf(A) === null && (await sectionOf(A)).form === null, q(left));

  // 9. A lost reply (F2): the reply to the note's POST is dropped after the server answered; the page settles by the
  // one GET and shows the note as saved, and the stored record carries the request id that POST sent.
  await A.front();
  await A.go(server, PAGE, pageReady(3));
  await openNote(A, "add", WORDS.lost);
  count = ledgerFiles(server).length;
  await A.send("Fetch.enable", { patterns: [{ urlPattern: `*${NOTES}`, requestStage: "Response" }] });
  mark = requests.length;
  await A.click(`${S} button[data-save]`);
  const lost = await A.nextPaused(NOTES);
  check("9. the server answered 201 before the reply was dropped", lost?.responseStatusCode === 201, q(lost?.responseStatusCode));
  if (lost) await A.send("Fetch.failRequest", { requestId: lost.requestId, errorReason: "ConnectionClosed" });
  await A.send("Fetch.disable");
  const settled = await A.waitFor(`${savedNote(WORDS.lost)} && document.querySelector(${q(`${S} [data-note-saved]`)})
    ?.textContent.trim() === "Saved."`);
  const sent9 = posted(mark, NOTES);
  const gets9 = requests.slice(mark).filter((r) => r.method === "GET" && new URL(r.url).pathname === SETTLE);
  const stored9 = ledgerFiles(server);
  check("9. the page settles by the GET and shows the note as saved; exactly one POST was sent", settled
    && sent9.length === 1 && gets9.length === 1, q({ posts: sent9.length, gets: gets9.length }));
  check("9. the stored record's request_id is the one in that POST's body, and nothing else was stored",
    stored9.length === count + 1 && stored9.at(-1).request_id === sent9[0]?.json.request_id
    && stored9.at(-1).text === WORDS.lost && sameOrigin(stored9.at(-1).basis.event, sent9[0]?.json.origin),
  q(stored9.at(-1)));
  const binding = Object.keys(gets9[0]?.headers ?? {}).some((name) => name.toLowerCase() === "x-second-order-account");
  check(`9. the settle GET asked for the record after the POST's parent, ${accounts ? "with" : "without"} the account `
    + "binding header (the page's binding in accounts mode; none in local-operator mode)", gets9.length === 1
    && new URL(gets9[0].url).searchParams.get("parent") === sent9[0]?.json.parent_note_id && binding === accounts,
  q(gets9[0]?.headers));
  await shot(A, 9, 1280, intoView(S));

  // 10. The phone, at 390 px, on a second server: steps 1, 3 and 4 again (2 as the way to 3).
  const phone = await startServer(join(root, "served-phone"));
  await A.width(PHONE);
  await A.go(phone, PAGE, pageReady(1));
  const p1 = await sectionOf(A);
  const p1small = await A.small(`${S} ${TARGETS}`);
  check("10. at 390 px step 1: not followed, Follow…, no sideways scroll, targets at least 44 px", p1.thread === "none"
    && same(p1.openers, ["follow:Follow…"]) && await A.fits() && p1small.length === 0, q(p1small));
  await A.click(`${S} button[data-open-form="follow"]`);
  await A.waitFor(`document.activeElement?.matches(${q(`${S} textarea[data-field="text"]`)}) ?? false`);
  const p1form = await A.small(`${S} ${TARGETS}`);
  check("10. at 390 px the opened form fits and its targets are at least 44 px", await A.fits() && p1form.length === 0,
    q(p1form));
  await shot(A, 1, 390, intoView(`${S} form[data-form="event-note"]`));
  await A.type(WORDS.follow);
  await A.click(`${S} button[data-save]`);
  check("10. at 390 px the note is saved on version 1", await A.waitFor(savedNote(WORDS.follow))
    && (await sectionOf(A)).records.at(-1)?.version === "Saved on version 1" && await A.fits());
  await A.go(phone, "/", HOME);
  await openStrip(A);
  await openFolds(A);
  await closeWith(A, TRACK_ROW, WORDS.close);
  check("10. at 390 px step 2: closed from My tracking, opened from its strip", await A.waitFor(`!!document
    .querySelector("#desk-tracking [data-closing-saved]")`) && await A.fits());
  moveVersion(phone, "v2");
  await A.go(phone, "/", HOME);
  const strip = await openStrip(A);
  await sleep(200);
  const p3 = await trackingOf(A);
  const p3small = await A.small(`#desk-tracking ul[data-track-group="updated"] ${TARGETS}, button[data-tracking-strip]`);
  check("10. at 390 px step 3: the strip counts it; the Updated group with its line and Reopen; no sideways scroll; "
    + "targets at least 44 px", strip?.startsWith("My tracking: 1 updated · ") && !strip.includes("cannot") && p3.group?.name
    === "Updated after you closed it" && p3.updated[0]?.line === UPDATED && await A.fits() && p3small.length === 0,
  q({ strip, updated: p3.updated, small: p3small }));
  await shot(A, 3, 390, intoView('#desk-tracking ul[data-track-group="updated"]', "center"));
  await A.click("#desk-tracking a[data-reopen]");
  await A.waitFor(`${pageReady(2)} && document.activeElement?.matches(${q(`${S} textarea[data-field="text"]`)})`);
  await sleep(300);
  const p4 = await sectionOf(A);
  const p4small = await A.small(`${S} ${TARGETS}`);
  check("10. at 390 px step 4: \"Reopen with a note\" with the note field focused and in view; no sideways scroll; "
    + "targets at least 44 px", p4.form?.heading === "Reopen with a note" && p4.form.focused && p4.form.inView
    && await A.fits() && p4small.length === 0, q({ form: p4.form, small: p4small }));
  await shot(A, 4, 390, intoView(`${S} form[data-form="event-note"]`, "center"));
  await A.type(WORDS.reopen);
  await A.click(`${S} button[data-save]`);
  const p4saved = await A.waitFor(savedNote(WORDS.reopen));
  await A.go(phone, "/", HOME);
  await openFolds(A);
  const p4t = await trackingOf(A);
  check("10. at 390 px the note reopens the thread: Home has no Updated group and lists it open; no sideways scroll",
    p4saved && p4t.group === null && p4t.open?.basis === "Saved on version 2 · no verified update since"
    && await A.fits(), q(p4t));
  await A.width(DESKTOP);

  // 11. Throughout: every request local, the only POSTs the event's notes and closings, no unexpected console error,
  // and the follow-ups and rounds folders as they were.
  const outside = requests.filter((r) => !bases.some((base) => r.url.startsWith(base)) && !r.url.startsWith("data:")
    && r.url !== "about:blank");
  check("11. every request was local", outside.length === 0, q(outside.slice(0, 3)));
  const writes = requests.filter((r) => r.method !== "GET");
  const eventWrite = (url) => bases.some((base) => url === `${base}${NOTES}` || url === `${base}${CLOSINGS}`);
  check("11. the only POSTs went to the event's notes and closings, one per save (21)", writes.length === 21
    && writes.every((r) => r.method === "POST" && eventWrite(r.url)), q(writes.map((r) => `${r.method} ${r.url}`)));
  // Expected: the refusals of steps 7, 8 and 8b (one 422, five 409) and the reply dropped in step 9, on event writes.
  const expected = (e) => eventWrite(e.url) && (/status of 4(09|22)/.test(e.text) || /net::ERR_CONNECTION_CLOSED/.test(e.text));
  const unexpected = errors.filter((e) => !expected(e));
  check("11. no console error but the six refusals and the dropped reply this check made", unexpected.length === 0
    && errors.filter(expected).length === 7, q(errors));
  check("11. the only dialog was the leave-page question of step 8b, the page left with words not kept",
    same(dialogs.map((d) => [d.tab, d.type]), [["A", "beforeunload"]]), q(dialogs));
  for (const [name, one] of [["the first server", server], ["the phone's server", phone]]) {
    check(`11. ${name}: the follow-ups and release-rounds folders are byte-identical before and after`,
      same(one.others(), one.before), q({ before: one.before, after: one.others() }));
  }
  await A.close();
} catch (error) {
  check("the event follow-up check ran to completion", false, error?.stack ?? String(error));
} finally {
  for (const child of children) { try { child.kill(); } catch { /* gone */ } }
  await sleep(500);
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`Screenshots: ${screens}`);
console.log(`${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
