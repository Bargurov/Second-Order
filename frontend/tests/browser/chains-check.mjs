// Browser acceptance check for the general event chains (design 2026-11-15, section 12, "One browser check"), in one
// headless Chrome against tests/review_browser_server.py --chains: the SYNTHETIC copper world with its one copper
// chain, an Event Inbox seeded from a simulated EIA feed, the synthetic fuels mechanism files, synthetic snapshots and
// one general fuels chain pinned on them (tests/chains_browser_world.py), all in temporary folders. Server A is the
// local operator; it runs steps 1 to 16, 18 and 19, here. Server B, in accounts mode on its own folder, runs step 17.
// Server C, the local operator on a third folder with a world of its own, runs steps 20 to 22, in
// chains-reproductions.mjs: the owner's reproductions 1 and 2 and the Desk's Evidence changed. Between page loads the
// check adds or removes snapshots with tests/chains_browser_world.py (and edits the synthetic mechanism content with
// its edit-content, on server C) and, for one sub-check of step 16, edits the chain's version file by hand and puts its
// bytes back. Step 13 fails the response with the DevTools Fetch domain after the server saved and counts the POSTs,
// as desk-check does. Each of the twenty-two steps is its own block; a step passes when every check in it passes. Every
// owner text is a marked test value. No model, provider or real feed is contacted, no key is read, and nothing is
// written outside the temporary folders. The Chrome plumbing is metals-kit.mjs's, as copper-events-check uses it; the
// step runner, the servers, the served folder's files and the page helpers are chains-kit.mjs's.
//
//   cd frontend; npm run build; npm run test:browser:chains
import { randomBytes } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, same, sleep, startChrome } from "./metals-kit.mjs";
import { CHAIN, CHAIN_PATH, CHAIN_TITLE, CHAINS, chainRecords, eventPath, FIRST_JUDGMENTS, lastChainRecord, lastNote,
  LINK_IDS, MARK, NEEDS_APPROVAL, NO_APPROVAL, notes, pageKit, q, readJson, recordFolder, reviewServers, stepRunner,
  versionFile } from "./chains-kit.mjs";
import { reproductions } from "./chains-reproductions.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const STEPS = 22;
const PASSWORDS = { admin: "synthetic-admin-pass", "reader-a": "synthetic-reader-a" };  // tests/account_fakes.py
const COPPER_CHAIN = "synthetic-world-chain";  // tests/event_chain_fakes.py WORLD_CHAIN
// tests/chain_fakes.py and tests/chains_browser_world.py.
const ENTRY_TITLE = "Simulated: refineries run at high rates";
const ENTRY_EXCERPT = "Simulated excerpt: refinery runs stayed high while product stocks rose over the week.";
const EDITED_TITLE = `${ENTRY_TITLE} (title edited in the feed)`;
const OTHER_TITLE = "Simulated: natural gas storage rose";
const ADDED = ["Simulated: distillate stocks fell again", "Simulated: jet fuel demand held steady"];
const EIA_LABEL = "EIA: Today in Energy";
const GAP_LINE = "Not held: the gasoline and diesel cracks apart.";
const CARGO_CLAIM = "Simulated carriers that index surcharges to published fuel prices can pass much of a fuel cost on "
  + "to shippers";
const FIXED_CLAIM = "simulated carriers on fixed rates absorb more of it";
const SENTENCE = `${CARGO_CLAIM}; ${FIXED_CLAIM}.`;
// A fuels item as the content holds it now: labelled as current, outside the approved basis (chainWords.ts currentLine;
// second_order/chain_served.py SECTOR_RESTS and CURRENT_ITEM).
const NOW_LABEL = "Now, outside the approved basis: ";
const SECTOR_PINNED = "The claim from a fuels channel's effect text, its lag and the lines chosen from what flips it, as "
  + "pinned.";
const SHIPPING_NOW = 'Shown as the content holds it now, outside the approved basis: "Simulated: shipping logistics", '
  + "Claude (AI-drafted), unreviewed.";
// The snapshots: A (written with the world), then same, new, revised and later, each requested a day after the last.
const DAYS = { a: ["2026-11-04", "2026-10-30"], same: ["2026-11-05", "2026-10-30"], partial: ["2026-11-06", "2026-10-30"], new: ["2026-11-06", "2026-11-02"],
  revised: ["2026-11-07", "2026-11-02"], later: ["2026-11-08", "2026-11-03"] };
// The fixed words the pages and the server use (frontend/src/chains.ts, chainWords.ts, EventChainBlock.tsx;
// second_order/chain_records.py, chain_basis.py, chain_compare.py, chain_figures.py, fuels_changes.py).
const BASIS_CHANGED = "What this page showed has changed since it was loaded. Your draft is kept: review the change, "
  + "then save again.";
const STALE = "The parent is not the latest reading; reload to see it";
const WATCHED_NOTE = "Listed because they come from a source this chain watches. Nothing matched them to it.";
const NONE_HERE = "No chain analysis starts from this entry.";
const NONE_NOTE = "A chain is prepared as reviewed content in a work session; it will be listed here and on the Desk.";
const NOT_A_CAUSE = "Your choice is your judgment. The project does not test it, and nothing here shows a cause.";
const MEANINGS = {
  holds: "You judge that this claim applies to this party in this horizon: the main mechanism reaches it and outweighs "
    + "the offsets listed",
  offset: "You judge that the offsets listed outweigh the main mechanism for this party in this horizon",
  neither: "You judge that neither reaches this party in this horizon",
  not_sure: "You do not judge it now",
};
const SNAPSHOT_GONE = "The snapshot this version was pinned on is not on this machine, or the snapshots do not verify";
const FIGURE_GONE = "Withheld: this snapshot is not on this machine, or the snapshots do not verify";
const horizonLine = (from, through) => `Short term: 90 days counted from ${from}, the day this machine first saw the `
  + `entry. That is not a verified publication date. The short term ends on ${through}; the long term is after it. `
  + "The check-by date of an expectation stays in your follow-up.";

const plusDays = (day, days) => new Date(Date.parse(`${day}T00:00:00Z`) + days * 86400000).toISOString().slice(0, 10);
const sorted = (value) => (Array.isArray(value) ? value.map(sorted) : value !== null && typeof value === "object"
  ? Object.fromEntries(Object.keys(value).sort().map((key) => [key, sorted(value[key])])) : value);
const sameRecord = (a, b) => same(sorted(a), sorted(b));  // A saved record's keys are sorted.
const requestId = () => randomBytes(16).toString("hex");

const root = mkdtempSync(join(tmpdir(), "second-order-chains-check-"));
const profile = join(root, "chrome");
const rootA = join(root, "a"), rootB = join(root, "b"), rootC = join(root, "c");
const children = [];
const { check, step, outcomes, extras } = stepRunner();
const servers = reviewServers({ repo, python, children });
const { start: startServer, stop: stopServer } = servers;
/** One change below server A's folder, by tests/chains_browser_world.py; returns what it printed. */
const world = (command, ...args) => servers.world(rootA, command, ...args);

try {
  mkdirSync(rootA);
  mkdirSync(rootB);
  mkdirSync(rootC);
  const serverA = await startServer(rootA, CHAINS);
  const baseA = servers.base();
  // Every request the page sends (requests), every uncaught page error (errors), and every request held by Fetch.
  const browser = await startChrome({ profile, children });
  const { send, evaluate, waitFor, requests, errors } = browser;
  const page = pageKit(browser, servers.base);
  const { setValue, click, text, texts, count, nextPaused, since, open, blank, json, pagePost, chainsReady,
    chainReady, openChain, deskReady, openDesk, block, noteForm, openEvent, saveNote, threadRow, chainMarks,
    generalRows, pick, picks, choose, lineInput, sideOf } = page;
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // What the world pinned, read from the chain's version file below server A's folder.
  const pinned = readJson(versionFile(rootA));
  const entry = pinned.pin.event.item_id;
  const firstSeenDay = new Date(pinned.pin.event.first_seen_at).toISOString().slice(0, 10);
  const snapshotA = pinned.pin.snapshot.id;
  const desk0 = await json("/api/desk");
  const today = desk0.today;
  // Another Inbox entry, by its title in the inbox the server holds (the news-first Desk no longer lists new events).
  const other = (await json("/api/inbox")).items.find((item) => item.title === OTHER_TITLE)?.id;
  const snapshots = { a: snapshotA };
  const firstJudgments = FIRST_JUDGMENTS;

  // ============================================================== server A: the local operator
  await step(1, "Events › Chains lists the fuels chain and the copper chains; a copper row opens the copper page",
    async () => {
      await open("/");
      const reached = await waitFor(`!!document.querySelector('.site-subnav a[href="/events/chains"]')`, 15000) &&
        await click('.site-subnav a[href="/events/chains"]') && await waitFor(chainsReady, 15000);
      const nav = await evaluate(`[...document.querySelectorAll(".site-subnav a")].map((a) => [a.textContent.trim(),
        a.getAttribute("href"), a.getAttribute("aria-current")])`);
      check("1. the Events row (Feed, Analyze an event, My analyses, Chains, Market context) lists Chains between My "
        + "analyses and Market context, and it is current", reached && same(nav.map(([, href]) => href),
          ["/", "/events/analyze", "/analyses", "/events/chains", "/market-context"]) &&
        nav.find(([, href]) => href === "/events/chains")?.[2] === "page", q(nav));
      const row = await evaluate(`(() => { const li = document.querySelector('[data-domain="fuels"] li[data-chain-row="${CHAIN}"]');
        return li && { title: li.querySelector(".desk-title a").textContent, href: li.querySelector(".desk-title a").getAttribute("href"),
          event: li.querySelector(".ch-meta").textContent, state: li.dataset.state, pill: li.querySelector(".ch-pill").textContent,
          marks: [...li.querySelectorAll("[data-mark-text]")].map((m) => m.textContent) }; })()`);
      check("1. the fuels group lists the synthetic chain with its event, state, review state and reading state",
        same(row, { title: CHAIN_TITLE, href: CHAIN_PATH, event: `Event: ${ENTRY_TITLE}`, state: "available",
          pill: "Available", marks: ["awaiting your review", "no reading yet"] }), q(row));
      const copper = (await json("/api/theses/copper/event-chains")).chains.map((chain) => [chain.id, chain.title]);
      const rows = await evaluate(`[...document.querySelectorAll('[data-domain="copper"] li[data-copper-chain]')].map((li) =>
        [li.dataset.chainRow, li.querySelector(".desk-title a").textContent, li.querySelector(".desk-title a").getAttribute("href")])`);
      check("1. the copper group lists the copper chains of the synthetic copper world, each opening the copper page",
        copper.length === 1 && copper[0][0] === COPPER_CHAIN &&
        same(rows, copper.map(([id, title]) => [id, title, "/theses/copper/events"])), q({ rows, copper }));
      await click(`[data-domain="copper"] li[data-chain-row="${COPPER_CHAIN}"] .desk-title a`);
      check("1. a copper row opens the copper page with that chain", await waitFor(`location.pathname === "/theses/copper/events"
        && !!document.querySelector('[data-page="copper-events"] [data-chain="${COPPER_CHAIN}"]')`, 15000));
    });

  await step(2, "the entry's event page shows Chain analysis with Open chain; another entry shows the no-chain text",
    async () => {
      const shown = await openEvent(entry);
      const block2 = await evaluate(`(() => { const li = document.querySelector('#chain-analysis [data-entry-chains="some"] li[data-entry-chain="${CHAIN}"]');
        return li && { title: li.querySelector(".desk-title").textContent, meta: li.querySelector(".ch-meta").textContent,
          marks: [...li.querySelectorAll(".desk-marks li")].map((m) => m.textContent),
          open: [li.querySelector(".desk-actions a").textContent, li.querySelector(".desk-actions a").getAttribute("href")] }; })()`);
      check("2. the block names the chain, its version, state, review and reading state, with Open chain", shown &&
        same(block2, { title: CHAIN_TITLE, meta: "Version 1 · Available", marks: ["awaiting your review", "no reading yet"],
          open: ["Open chain", CHAIN_PATH] }), q(block2));
      check("2. Chain analysis is a block of its own under Your follow-up", await evaluate(`(() => {
        const follow = document.querySelector("#follow-up"), chain = document.querySelector("#chain-analysis");
        return !!follow && !!chain && !!(follow.compareDocumentPosition(chain) & Node.DOCUMENT_POSITION_FOLLOWING) &&
          chain.querySelector("h2")?.textContent === "Chain analysis"; })()`));
      await click(`#chain-analysis li[data-entry-chain="${CHAIN}"] .desk-actions a`);
      check("2. Open chain opens the chain page", await waitFor(chainReady, 15000));
      const none = other !== undefined && await openEvent(other);
      const empty = await evaluate(`(() => { const box = document.querySelector('#chain-analysis [data-entry-chains="none"]');
        return box && { lines: [...box.querySelectorAll("p.desk-line, p.desk-meta")].map((p) => p.textContent),
          link: [box.querySelector("a")?.textContent, box.querySelector("a")?.getAttribute("href")] }; })()`);
      check("2. another entry's page says no chain starts from it, in the fixed words, with a link to Chains", none &&
        same(empty, { lines: [NONE_HERE, NONE_NOTE], link: ["All chains", "/events/chains"] }), q(empty));
    });

  await step(3, "the chain page shows every link with Rests on, Assumes and Missing, in the fixed order, no typed figure",
    async () => {
      const shown = await openChain();
      const view = await json(`/api/chains/${CHAIN}`);
      const map = "[data-ex-map]";
      const mapOpen = await click(map + " > summary");
      const exclude = (value) => evaluate(`(() => {
        const choice = document.querySelector("[data-ex-map] select");
        if (!choice) return false;
        choice.value = ${q(value)};
        choice.dispatchEvent(new Event("change", { bubbles: true }));
        return choice.value === ${q(value)};
      })()`);
      check("3. setting aside the shared refining reference removes both main paths",
        mapOpen && await exclude("drivers:refining") &&
        await waitFor(`[...document.querySelectorAll("[data-party-map]")].filter(p =>
          p.textContent.includes("No main path shown")).length === 2`));
      check("3. restoring it restores both paths", await exclude("") &&
        await waitFor(`document.querySelectorAll("[data-party-map] .ex-aside").length === 0`));
      check("3. the separate capacity example counts the shared supply once",
        await click(map + " .ex-cap summary") && (await text(map + " .ex-result")).includes("Still short: 60"));
      await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 800, deviceScaleFactor: 2, mobile: true });
      await sleep(300);
      check("3. parties and shared-supply controls fit a phone while expanded",
        await evaluate(`document.querySelector(".ex-cap")?.open && document.documentElement.scrollWidth <= innerWidth`));
      await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
      await click(map + " > summary");
      const links = await evaluate(`[...document.querySelectorAll("[data-links] > li.ch-link")].map((li) => ({
        id: li.dataset.link, kind: li.dataset.kind, step: Number(li.dataset.step), role: li.dataset.role ?? null,
        parts: [...li.querySelectorAll(".ch-tri > div")].map((d) => [d.querySelector("dt").textContent, d.querySelector("dd").textContent.trim()]),
        says: [...li.querySelectorAll(".ch-say")].map((p) => p.textContent),
        figures: [...li.querySelectorAll("[data-figure]")].map((s) => s.textContent),
        missing: [...li.querySelectorAll(".ch-miss .ch-line")].map((s) => s.textContent) }))`);
      const rank = { event: 0, computed: 1, "mechanism:main": 2, "mechanism:offsetting": 3, "mechanism:alternative": 4,
        exposure: 5, not_held: 6 }, said = { same: "as pinned", filled: "filled", gap: "a gap" };  // chainWords CODE_WORDS
      const ranks = links.map((link) => rank[link.role ? `${link.kind}:${link.role}` : link.kind]);
      check("3. every link is shown, numbered in the chain's order: event, computed, main, offsetting, alternative, "
        + "exposures, not held", shown && same(links.map((link) => link.id), LINK_IDS) &&
        same(links.map((link) => link.step), LINK_IDS.map((_, at) => at + 1)) &&
        same(links.map((link) => link.id), view.links.map((link) => link.id)) &&
        ranks.every((value, at) => at === 0 || value >= ranks[at - 1]) && ranks.every((value) => value !== undefined),
        q(links.map((link) => [link.step, link.id, link.kind, link.role])));
      const parts = links.map((link, at) => {
        const served = view.links[at];
        return link.parts.length === 3 && same(link.parts.map(([title]) => title), ["Rests on", "Assumes", "Missing"]) &&
          link.parts.every(([, said]) => said !== "") &&
          link.parts[0][1] === `${served.rests_on.text} (${said[served.rests_on.state]})`.trim() &&
          same(link.missing, served.missing);
      });
      check("3. each link shows Rests on with its state, Assumes and Missing, in that order, none left out",
        parts.every(Boolean), q(links.filter((_, at) => !parts[at]).map((link) => [link.id, link.parts])));
      check("3. a gap names the link it belongs to under Missing; a link with none says Nothing named",
        same(links.find((link) => link.id === "basket")?.missing, [GAP_LINE]) &&
        same(links.find((link) => link.id === "split")?.missing, ["Nothing named"]));
      const current = await evaluate(`[...document.querySelectorAll("[data-links] > li.ch-link")].map((li) => {
        const rest = li.cloneNode(true);
        rest.querySelectorAll("[data-current], .ch-tri").forEach((node) => node.remove());
        return { id: li.dataset.link, voice: li.querySelector("[data-voice]").textContent,
          lines: [...li.querySelectorAll("[data-current]")].map((p) => p.textContent),
          unlabelled: rest.textContent.includes("AI-drafted") }; })`);
      const served = view.links.map((link) => (link.current ? [`${NOW_LABEL}${link.current.title} · `
        + `${link.current.author} · ${link.current.review.state}`] : []));
      check("3. a fuels mechanism's and a sector party's title, author and review state show in one line labelled as "
        + "current, outside the approved basis, never unlabelled; a mechanism's voice names only where its text comes from",
        same(current.find((one) => one.id === "run-rates")?.lines,
          [`${NOW_LABEL}Simulated: the refining driver · Claude (AI-drafted) · unreviewed`]) &&
        same(current.map((one) => one.lines), served) && served.filter((lines) => lines.length > 0).length === 5 &&
        !current.some((one) => one.unlabelled) && same(current.filter((one) => one.voice.includes(" from a fuels "))
          .map((one) => [one.id, one.voice]), [["run-rates", "conditional · from a fuels driver"],
          ["capacity", "conditional · from a fuels channel"], ["season", "conditional · from a fuels driver"]]),
        q(current));
      const authored = [pinned.title, ...pinned.links.flatMap((link) => [link.label, link.name, link.text, link.line,
        ...(link.assumes ?? [])])].filter((value) => typeof value === "string");
      const typed = authored.filter((value) => /\d/.test(value));
      const shownDigits = links.filter((link) => link.kind !== "computed").flatMap((link) => link.says)
        .filter((value) => /\d/.test(value));
      check("3. no typed figure: the chain's own text holds no digit, and no link shows one outside a computed figure",
        authored.length >= LINK_IDS.length && typed.length === 0 && shownDigits.length === 0, q({ typed, shownDigits }));
      const computed = links.filter((link) => link.kind === "computed");
      check("3. the computed links show figures filled by code from the snapshot, as the server filled them",
        computed.length === 2 && /\$\d/.test(computed[0].figures[0] ?? "") && computed.every((link) =>
          link.figures.length === 1 && link.figures[0] === view.links.find((one) => one.id === link.id).now.text),
        q(computed.map((link) => link.figures)));
    });

  await step(4, "the horizons line names the start day, that it is a first-seen day, and the boundary", async () => {
    const shown = await openChain();
    const line = await text("[data-horizon-line]");
    check("4. the line counts 90 days from the UTC day the entry was first seen, says it is no publication date, and "
      + "names the end of the short term", shown && line === horizonLine(firstSeenDay, plusDays(firstSeenDay, 90)),
    `${line} | ${horizonLine(firstSeenDay, plusDays(firstSeenDay, 90))}`);
  });

  await step(5, "the Desk lists the chain as awaiting review on the thread's row once the entry is followed", async () => {
    // The Events home (desk-view-0.5) lists the entry as a row: in the feed, or under Older events when its feed date is
    // more than 14 days old. The row is served with its chain mark; the chain itself waits in My tracking.
    let shown = await openDesk();
    const newsItem = async () => {
      const news = (await json("/api/desk")).news;
      return [...news.items, ...news.older].find((one) => one.id === entry) ?? null;
    };
    const card = `li[data-home-item="${entry}"]`;
    /** Every row of the home: the feed's after Show more, and Older events', opened. */
    const showRows = async () => {
      for (let i = 0; i < 10 && await count("button[data-show-more]"); i++) { await click("button[data-show-more]"); await sleep(80); }
      if (!(await evaluate(`document.querySelector("#home-older")?.open ?? false`))) await click("#home-older > summary");
      await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
    };
    await showRows();
    const before = await newsItem();
    check("5. before it is followed, the chain is a row of My tracking, awaiting review, and the Desk lists the entry "
      + "once, served with its chain mark and not followed", shown &&
      same(await generalRows(), [{ title: CHAIN_TITLE, waiting: "chain awaiting your review" }]) &&
      before?.chain === true && before.followed === false && (await count(card)) === 1,
    q({ rows: await generalRows(), item: before && { chain: before.chain, followed: before.followed } }));
    check("5. the Analyses row of Data status has a member for the chain",
      (await count(`[data-family="analyses"] [data-member="general-chain:${CHAIN}"]`)) === 1);
    // Follow: the entry's row, in the feed or under Older events, links to the entry's follow-up section.
    const followLink = `li[data-home-item="${entry}"] a[data-follow]`;
    check("5. the entry's row offers Follow", (await count(followLink)) === 1);
    await click(followLink);
    const followed = await waitFor(`location.pathname === ${q(eventPath(entry))} && location.hash === "#follow-up" &&
      !!document.querySelector('${block} [data-thread="none"]') && !!document.querySelector('${noteForm}')`, 15000);
    check("5. Follow opens the entry's follow-up block, and a first note follows it", followed &&
      await saveNote("", { note: `${MARK}following this entry to read its chain.` }) && notes(rootA).length === 1);
    shown = await openDesk();
    const chainLink = await evaluate(`(() => { const a = document.querySelector('${threadRow(entry)} [data-chain-of="${CHAIN}"] a');
      return a && [a.textContent, a.getAttribute("href")]; })()`);
    check("5. the thread's row carries the chain's line and the Chain link", shown &&
      same(await chainMarks(entry), ["chain awaiting your review"]) && same(chainLink, ["Chain", CHAIN_PATH]),
    q({ marks: await chainMarks(entry), chainLink }));
    const after = await newsItem();
    await showRows();
    check("5. the chain gets no second row, and the entry is served followed and with its chain mark, its row marked "
      + "Following", same(await generalRows(), []) && after?.followed === true && after.chain === true &&
      (await count(`li[data-home-item="${entry}"] [data-following]`)) === 1,
    q({ rows: await generalRows(), item: after && { chain: after.chain, followed: after.followed } }));
  });

  await step(6, "a review is saved; a reading is refused before approval and accepted after it", async () => {
    let shown = await openChain();
    check("6. before approval the page offers no reading form and says why", shown &&
      (await count('[data-form="reading"]')) === 0 && (await text("[data-reading-closed]")) === NEEDS_APPROVAL);
    const view = await json(`/api/chains/${CHAIN}`);
    const refused = await pagePost(`/api/chains/${CHAIN}/readings`, "X-Second-Order-Chain", {
      request_id: requestId(), parent_reading_id: null, chain_sha256: view.binding.chain_sha256, approval_id: "f".repeat(64),
      basis_id: view.basis_id, judgments: firstJudgments, line: `${MARK}a reading sent before any approval.` });
    check("6. a reading sent before approval is refused with 409 and writes nothing", refused.status === 409 &&
      refused.body?.detail === NO_APPROVAL && chainRecords(rootA, "readings").length === 0, q(refused));
    await click('[data-form="review"] input[data-status="approved"]');
    await setValue("[data-review-notes-input]", `${MARK}each link names what it rests on.`);
    await click("[data-save-review]");
    const approved = await waitFor(`document.querySelector('[data-page="chain"]')?.dataset.approval === "approved" &&
      !!document.querySelector('[data-form="reading"]')`, 15000);
    const review = chainRecords(rootA, "reviews").length === 1 ? lastChainRecord(rootA, "reviews") : null;
    check("6. the review is saved as one record, approved, by the local operator", approved &&
      review?.status === "approved" && review.notes === `${MARK}each link names what it rests on.` &&
      review.account.username === "operator" && (await text("[data-approval-state]")) === "This version is approved.",
    q(review));
    const line = `${MARK}the freight parties look closest to me.`;
    await choose(firstJudgments);
    await setValue(lineInput, line);
    const basis = (await json(`/api/chains/${CHAIN}`)).basis_id;
    await click("[data-save-reading]");
    shown = await waitFor(`!!document.querySelector('[data-saved-reading]')`, 15000);
    const reading = chainRecords(rootA, "readings").length === 1 ? lastChainRecord(rootA, "readings") : null;
    check("6. after approval the reading is accepted: one record, bound to the basis the page showed, snapshot A",
      shown && reading?.line === line && sameRecord(reading.judgments, firstJudgments) && reading.basis_id === basis &&
      reading.seen.snapshot === snapshotA && reading.account.username === "operator" &&
      (await text("[data-saved-reading] [data-reading-line]")) === line, q(reading));
  });

  await step(7, "each exposure shows its claim, its main mechanisms and only its own offsets, and each word's meaning",
    async () => {
      const shown = await openChain() && await waitFor(`!!document.querySelector('[data-form="reading"] [data-exposure]')`);
      const exposures = await evaluate(`[...document.querySelectorAll('[data-form="reading"] [data-exposure]')].map((s) => ({
        id: s.dataset.exposure, name: s.querySelector("h3").textContent, sentence: s.querySelector("[data-claim]")?.textContent,
        claim: s.querySelector("[data-claim] mark")?.textContent, restsOn: s.querySelector("[data-rests-on]")?.textContent ?? "",
        main: [...s.querySelectorAll("[data-main] [data-mechanism]")].map((m) => m.dataset.mechanism),
        offsets: [...s.querySelectorAll("[data-offsets] [data-mechanism]")].map((m) => m.dataset.mechanism),
        noOffset: s.querySelector("[data-offsets]")?.textContent.includes("none listed"),
        meanings: [...s.querySelectorAll("[data-meaning]")].map((m) => [m.dataset.meaning, m.textContent]),
        notCause: s.querySelector("[data-not-a-cause]")?.textContent,
        choices: [...s.querySelectorAll("fieldset[data-horizon]")].map((f) => [f.dataset.horizon,
          [...f.querySelectorAll("input[data-judgment]")].map((i) => i.dataset.judgment)]) }))`);
      const meanings = Object.entries(MEANINGS).map(([word, meaning]) => [word, `${word.replace("_", " ")}: ${meaning}.`]);
      const choices = ["short_term", "long_term"].map((horizon) => [horizon, Object.keys(MEANINGS)]);
      const [cargo, fixed] = exposures;
      check("7. two exposures, one party each, with their claims marked inside their channel's sentence", shown &&
        exposures.length === 2 && cargo.id === "cargo-owners" && fixed.id === "fixed-carriers" &&
        cargo.claim === CARGO_CLAIM && fixed.claim === FIXED_CLAIM && cargo.sentence === SENTENCE &&
        fixed.sentence === SENTENCE, q(exposures.map(({ id, claim, sentence }) => ({ id, claim, sentence }))));
      check("7. each claim's Rests on names its channel's author and review state once, after what was pinned, and "
        + "only as current, outside the approved basis", exposures.every((one) => one.restsOn.startsWith(SECTOR_PINNED)
        && one.restsOn.endsWith(` ${SHIPPING_NOW}`) && one.restsOn.split("AI-drafted").length === 2),
      q(exposures.map((one) => one.restsOn)));
      check("7. the main mechanism reaches both; the offsetting one is listed only for the party it names",
        same(cargo.main, ["run-rates"]) && same(cargo.offsets, ["capacity"]) && same(fixed.main, ["run-rates"]) &&
        same(fixed.offsets, []) && fixed.noOffset, q(exposures.map(({ id, main, offsets }) => ({ id, main, offsets }))));
      check("7. each exposure shows the four words for both horizons, each meaning beside them, and the sentence on cause",
        exposures.every((one) => same(one.meanings, meanings) && same(one.choices, choices) && one.notCause === NOT_A_CAUSE),
        q(exposures.map((one) => one.meanings)));
    });

  await step(8, "a note with an expectation and a date, saved on the chain page, is the same thread the event page shows",
    async () => {
      const shown = await openChain();
      const expectation = `${MARK}freight surcharges move before fares do.`;
      const checkBy = plusDays(today, 30);
      const before = notes(rootA).length;
      const saved = shown && await saveNote("#follow-up", { note: `${MARK}an expectation saved on the chain page.`,
        expectation, checkBy });
      const record = notes(rootA).length === before + 1 ? lastNote(rootA) : null;
      check("8. the chain page saves the note with its expectation and check-by date as one record in the ledger", saved &&
        record?.expectation === expectation && record.check_by === checkBy && record.about?.id === entry, q(record));
      const onChain = await evaluate(`[...document.querySelectorAll('#follow-up ${block} li[data-record]')].map((li) => li.dataset.record)`);
      const event = await openEvent(entry);
      const onEvent = await evaluate(`[...document.querySelectorAll('${block} li[data-record]')].map((li) => li.dataset.record)`);
      check("8. the event page shows the same thread: the same records in the same order", event && onChain.length === 2 &&
        same(onChain, onEvent) && onEvent.at(-1) === record?.note_id, q({ onChain, onEvent }));
    });

  await step(9, "a same-data snapshot: the chain shows the quiet line and the Desk row adds nothing", async () => {
    await openDesk();
    const before = await chainMarks(entry);
    await blank();
    snapshots.same = world("add-snapshot", "--kind", "same");
    const shown = await openChain();
    const since = await evaluate(`(() => { const box = document.querySelector("[data-since]");
      return box && { against: box.dataset.since, counted: box.dataset.counted, items: [...box.querySelectorAll("li[data-since-kind]")]
        .map((li) => ({ kind: li.dataset.sinceKind, counted: li.dataset.counted, lines: [...li.querySelectorAll("[data-since-line]")]
          .map((p) => p.textContent), mark: li.querySelector("[data-not-counted]")?.textContent ?? null })) }; })()`);
    check("9. Since your reading shows the server's line for the same data, listed and not counted", shown &&
      same(since, { against: "reading", counted: "0", items: [{ kind: "prices", counted: "no", lines: [
        `Requested again on ${DAYS.same[0]}; the prices are the same as your reading's, through ${DAYS.same[1]}.`],
      mark: "not counted" }] }), q(since));
    check("9. the chain stays Available: a same-data refresh is not newer data",
      (await evaluate(`document.querySelector('[data-page="chain"]').dataset.state`)) === "available");
    // A later retrieval of the same prices in which one series cannot be compared: never one box; Then beside Now, and
    // every Not compared line of the server below them. The snapshot is removed again before the Desk is read.
    const partial = world("add-snapshot", "--kind", "partial");
    try {
      await openChain();
      const parted = await evaluate(`(() => ({ one: document.querySelectorAll("[data-same-data]").length,
        boxes: document.querySelectorAll("[data-then-now]").length,
        then: document.querySelectorAll('[data-then-now] [data-side="then"]').length,
        lines: [...document.querySelectorAll("[data-compared-line]")].map((p) => p.textContent) }))()`);
      // The compared lines sit under each Then-and-Now box, so the whole list is the pair once per box.
      const pair = [`Requested again on ${DAYS.partial[0]}; the prices it could compare are the same as your reading's, `
        + `through ${DAYS.partial[1]}.`, "Not compared: New York Harbor diesel is not stored in both snapshots."];
      check("9. a same-prices refresh with a series not compared is Then beside Now, never one box, with every Not compared line",
        parted && parted.one === 0 && parted.boxes > 0 && parted.then === parted.boxes &&
        same(parted.lines, Array.from({ length: parted.boxes }, () => pair).flat()), q(parted));
    } finally {
      world("drop-snapshot", "--id", partial);
    }
    await openDesk();
    const after = await chainMarks(entry);
    const served = (await json("/api/desk")).follow_ups.threads.items.find((one) => one.about.id === entry)?.chain?.lines;
    check("9. the Desk row adds nothing for it", same(before, []) && same(after, []) && same(served, []) &&
      same(await generalRows(), []), q({ before, after, served }));
  });

  await step(10, "a snapshot with new dates: the Desk row reads \"new prices since your reading\"", async () => {
    await blank();
    snapshots.new = world("add-snapshot", "--kind", "new");
    const shown = await openDesk();
    check("10. the thread's row carries the line, once", shown &&
      same(await chainMarks(entry), ["new prices since your reading"]), q(await chainMarks(entry)));
    await openChain();
    check("10. the chain page names the new prices, counted, and the state is Newer data is held",
      same(await texts("[data-since] li[data-since-kind] [data-since-line]"),
        [`New prices through ${DAYS.new[1]} since your reading.`]) &&
      (await evaluate(`document.querySelector("[data-since]").dataset.counted`)) === "1" &&
      (await text(".ch-state .ch-pill")) === "Newer data is held");
  });

  await step(11, "Then (the reading's snapshot) and Now are shown; What you approved still names the pinned snapshot",
    async () => {
      const shown = await openChain();
      const view = await json(`/api/chains/${CHAIN}`);
      const sides = [];
      for (const link of ["basket", "split"]) sides.push([link, await sideOf(link, "then"), await sideOf(link, "now")]);
      const expected = sides.every(([link, then, now]) => {
        const served = view.links.find((one) => one.id === link);
        return then?.heading === `Then · what your reading saw · snapshot of ${DAYS.a[0]} · prices through ${DAYS.a[1]}` &&
          now?.heading === `Now · the latest · snapshot of ${DAYS.new[0]} · prices through ${DAYS.new[1]}` &&
          then.figure === served.then.text && now.figure === served.now.text && served.then.snapshot_id === snapshotA &&
          served.now.snapshot_id === snapshots.new;
      });
      check("11. each computed link shows Then from the reading's snapshot and Now from the latest, each with its dates",
        shown && expected && sides[0][1].figure !== sides[0][2].figure, q(sides));
      const approvedBasis = await evaluate(`(() => { const box = document.querySelector('[data-basis="approved"]');
        return box && { heading: box.querySelector(".ch-h").textContent, snapshot: box.querySelector('[data-fact="snapshot"]')?.textContent,
          figures: [...box.querySelectorAll("[data-computed]")].map((li) => [li.dataset.computed, li.textContent]) }; })()`);
      check("11. What you approved still names snapshot A, with its figures as they were then",
        same(approvedBasis, { heading: "What you approved · fixed",
          snapshot: `The snapshot of ${DAYS.a[0]} (prices through ${DAYS.a[1]})`,
          figures: view.bases.approved.computed.map((figure) => [figure.id, figure.text]) }) &&
        view.bases.approved.snapshot.id === snapshotA && approvedBasis.figures[0][1] === sides[0][1].figure, q(approvedBasis));
      check("11. the approval is still current", (await evaluate(`document.querySelector('[data-page="chain"]').dataset.approval`))
        === "approved" && view.approval.state === "approved");
    });

  await step(12, "with the page open a further snapshot arrives: 409, the draft kept, the change listed; saved again",
    async () => {
      const shown = await openChain();
      const draft = { "cargo-owners": { short_term: "offset", long_term: "neither" },
        "fixed-carriers": { short_term: "neither", long_term: "holds" } };
      const line = `${MARK}a second reading, typed while the page was open.`;
      await choose(draft);
      await setValue(lineInput, line);
      // Another writer saves a reading on the same basis: the page's parent is stale, a 409 that is not about the basis.
      const view = await json(`/api/chains/${CHAIN}`);
      const otherWriter = await pagePost(`/api/chains/${CHAIN}/readings`, "X-Second-Order-Chain", {
        request_id: requestId(), parent_reading_id: view.binding.parent_reading_id, chain_sha256: view.binding.chain_sha256,
        approval_id: view.binding.approval_id, basis_id: view.basis_id,
        judgments: { "cargo-owners": { short_term: "neither", long_term: "neither" },
          "fixed-carriers": { short_term: "neither", long_term: "neither" } },
        line: `${MARK}a reading saved by another writer while the page was open.` });
      const mark = requests.length;
      const before = chainRecords(rootA, "readings").length;
      await click("[data-save-reading]");
      const staleShown = await waitFor(`(document.querySelector('[data-form="reading"] [data-save-state] p')?.textContent ?? "")
        === ${q(STALE)}`, 15000);
      check("12. a 409 that is not about the basis shows the server's own message, keeps the draft and lists no change",
        shown && otherWriter.status === 201 && staleShown && (await count("[data-basis-changed]")) === 0 &&
        same(await picks(), draft) && (await evaluate(`document.querySelector(${q(lineInput)}).value`)) === line &&
        chainRecords(rootA, "readings").length === before && since(mark, "POST", "/readings") === 1, q(otherWriter));
      await waitFor(`!document.querySelector('[data-save-reading]').disabled`);
      snapshots.revised = world("add-snapshot", "--kind", "revised");
      await click("[data-save-reading]");
      const boxed = await waitFor(`!!document.querySelector("[data-basis-changed]")`, 15000) &&
        await waitFor(`document.querySelectorAll("[data-basis-changes] li").length > 0`, 15000);
      const box = await evaluate(`(() => { const box = document.querySelector("[data-basis-changed]");
        return box && { said: box.querySelector("p b")?.textContent, changes: [...box.querySelectorAll("[data-basis-changes] li")]
          .map((li) => li.textContent), aboveForm: !!(box.compareDocumentPosition(document.querySelector('[data-form="reading"]'))
          & Node.DOCUMENT_POSITION_FOLLOWING) }; })()`);
      check("12. Save reading answers 409: nothing written, the draft still in the form, what changed listed above it",
        boxed && same(box, { said: BASIS_CHANGED, changes: [`A fuels snapshot retrieved on ${DAYS.revised[0]}.`],
          aboveForm: true }) && same(await picks(), draft) &&
        (await evaluate(`document.querySelector(${q(lineInput)}).value`)) === line &&
        chainRecords(rootA, "readings").length === before, q(box));
      check("12. the reloaded page lists the revised prices in Since your reading", same(
        await texts("[data-since] li[data-since-kind] [data-since-line]"),
        [`EIA revised 3 prices already held, on ${DAYS.revised[1]}.`]));
      draft["fixed-carriers"].long_term = "offset";
      await pick("fixed-carriers", "long_term", "offset");
      check("12. while the owner edits, the change list stays", (await count("[data-basis-changes] li")) === 1 &&
        same(await picks(), draft));
      const basis = (await json(`/api/chains/${CHAIN}`)).basis_id;
      await click("[data-save-reading]");
      const saved = await waitFor(`!!document.querySelector('[data-saved-reading]') && !document.querySelector("[data-basis-changed]")
        && (document.querySelector("[data-saved-reading] [data-reading-line]")?.textContent ?? "") === ${q(line)}`, 15000);
      const reading = chainRecords(rootA, "readings").length === before + 1 ? lastChainRecord(rootA, "readings") : null;
      check("12. saving again records the new basis: the revised snapshot, as the page showed it", saved &&
        reading?.line === line && sameRecord(reading.judgments, draft) && reading.basis_id === basis &&
        reading.seen.snapshot === snapshots.revised && since(mark, "POST", "/readings") === 3, q(reading?.seen));
    });

  await step(13, "a lost reply to a reading: the check finds the record and shows it; one request was sent", async () => {
    const shown = await openChain();
    const line = `${MARK}a third reading, whose reply is lost on the way back.`;
    await choose(firstJudgments);
    await setValue(lineInput, line);
    await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/chains/*/readings", requestStage: "Response" },
      { urlPattern: "*/api/chains/*/after*", requestStage: "Request" }] });
    const mark = requests.length, before = chainRecords(rootA, "readings").length;
    await click("[data-save-reading]");
    const lost = await nextPaused("/readings");
    check("13. the server answered 201 before the reply was lost", shown && lost?.responseStatusCode === 201);
    await send("Fetch.failRequest", { requestId: lost.requestId, errorReason: "Failed" });
    const asked = await nextPaused("/after");
    check("13. the form locks while the saved readings are read, and the one record exists", asked !== null &&
      (await text('[data-form="reading"] [data-save-state="settling"]')) === "Checking the saved records…" &&
      await evaluate(`document.querySelector('[data-save-reading]').disabled && document.querySelector(${q(lineInput)}).disabled`) &&
      chainRecords(rootA, "readings").length === before + 1);
    await send("Fetch.continueRequest", { requestId: asked.requestId });
    await send("Fetch.disable");
    const record = lastChainRecord(rootA, "readings");
    check("13. the settling read shows the reading as saved; exactly one POST and one settling read were sent",
      await waitFor(`!!document.querySelector('[data-saved-reading="${record.reading_id}"]')`, 15000) &&
      (await text(`[data-saved-reading="${record.reading_id}"] [data-reading-line]`)) === line && record.line === line &&
      since(mark, "POST", "/readings") === 1 && since(mark, "GET", "/after") === 1 &&
      chainRecords(rootA, "readings").length === before + 1 && (await text('[data-save-state="saved"]')) === "Saved.",
    q({ posts: since(mark, "POST", "/readings"), reads: since(mark, "GET", "/after") }));
  });

  let added = [];
  await step(14, "the simulated feed adds two entries: the chain lists both with the fixed sentence about relevance",
    async () => {
      await blank();
      snapshots.later = world("add-snapshot", "--kind", "later");  // A fuels refresh with new and revised prices.
      await openDesk();
      await click("[data-refresh]");  // The Desk's one Refresh (desk-refresh-0.1): on this server, the inbox feeds.
      const refreshed = await waitFor(`!!document.querySelector("[data-refresh-outcome]")`, 20000);
      const shown = refreshed && await openChain();
      const watched = await evaluate(`(() => { const li = document.querySelector('[data-since] li[data-since-kind="watched"]');
        return li && { counted: li.dataset.counted, title: li.querySelector(".ch-title-line").textContent,
          note: li.querySelector(".ch-meta").textContent.replace(/\\s+/g, " "),
          entries: [...li.querySelectorAll("li[data-entry]")].map((e) => ({ id: e.dataset.entry, title: e.querySelector("span").textContent,
            open: e.querySelector("[data-open-event]").getAttribute("href"), follow: e.querySelector("[data-follow]").getAttribute("href") })) }; })()`);
      added = watched?.entries ?? [];
      check("14. both new entries are listed, with the fixed sentence that nothing matched them to the chain", shown &&
        watched?.counted === "yes" && watched.title === `2 new entries from ${EIA_LABEL}` && watched.note === WATCHED_NOTE &&
        same(added.map((one) => one.title).sort(), [...ADDED].sort()) &&
        added.every((one) => one.open === eventPath(one.id) && one.follow === `${eventPath(one.id)}#follow-up`), q(watched));
      check("14. the same refresh's prices are named by the server's lines", same(
        await texts('[data-since] li[data-since-kind="prices"] [data-since-line]'),
        [`New prices through ${DAYS.later[1]} since your reading.`,
          `EIA revised 3 prices already held, on ${DAYS.revised[1]}.`]));
      await click(`[data-since] li[data-entry="${added[0]?.id}"] [data-follow]`);
      check("14. Follow on a listed entry opens that entry's follow-up section", added.length === 2 &&
        await waitFor(`location.pathname === ${q(eventPath(added[0].id))} && location.hash === "#follow-up" &&
          !!document.querySelector('#follow-up [data-follow-up-block=${q(added[0].id)}] [data-thread="none"]')`, 15000));
      await openDesk();
      const marks = await chainMarks(entry);
      check("14. the Desk row names the new prices, the revised prices and the new entries",
        ["new prices since your reading", "revised prices since your reading",
          `2 new entries from ${EIA_LABEL} since your reading`].every((line) => marks.includes(line)), q(marks));
    });

  await step(15, "the simulated feed changes the entry: Evidence changed, and the event link shows both versions",
    async () => {
      const shown = await openChain();
      const state = await evaluate(`({ state: document.querySelector('[data-page="chain"]').dataset.state,
        approval: document.querySelector('[data-page="chain"]').dataset.approval, pill: document.querySelector(".ch-state .ch-pill").textContent,
        reasons: [...document.querySelectorAll("[data-reason]")].map((r) => r.textContent) })`);
      check("15. the chain's evidence changed, its first reason names the later version, and the approval is no longer "
        + "current", shown && same({ ...state, reasons: state.reasons.slice(0, 1) }, { state: "evidence_changed",
        approval: "approved_earlier_basis", pill: "Evidence changed",
        reasons: ["The entry has a later version (2 of 2) than the one this chain was pinned on"] }) &&
        (await count('[data-form="reading"]')) === 0, q(state));
      const event = await evaluate(`(() => { const li = document.querySelector('li[data-link="event"]');
        return { title: li.querySelector("[data-event-title]").textContent,
          version: [...li.querySelectorAll(".ch-meta")].map((p) => p.textContent).find((t) => t.startsWith("Version")) ?? null,
          pinned: li.querySelector("[data-pinned]")?.textContent ?? null }; })()`);
      check("15. the event link shows the version held now beside the version the chain was pinned on",
        event.title === EDITED_TITLE && event.version?.startsWith("Version 2 of 2") &&
        event.pinned === `As pinned: ${ENTRY_TITLE}: ${ENTRY_EXCERPT}`, q(event));
      check("15. Since your reading names the entry's change", (await texts('[data-since] li[data-since-kind="entry"] .ch-title-line'))
        .includes("The entry changed from version 1 to version 2."));
      await openDesk();
      const marks = await chainMarks(entry);
      check("15. the Desk row says the chain's evidence changed, with what the refreshes brought", same(marks,
        ["the chain's evidence changed", "new prices since your reading", "revised prices since your reading",
          "the entry changed since your reading", `2 new entries from ${EIA_LABEL} since your reading`]), q(marks));
    });

  await step(16, "the pinned snapshot is removed: the figures are withheld with their reason; the rest renders",
    async () => {
      await blank();
      world("drop-snapshot", "--id", snapshotA);
      const shown = await openChain();
      const state = await evaluate(`({ state: document.querySelector('[data-page="chain"]').dataset.state,
        reasons: [...document.querySelectorAll("[data-reason]")].map((r) => r.textContent) })`);
      check("16. the chain cannot be verified, and the reasons name the missing snapshot", shown &&
        state.state === "cannot_verify" && state.reasons.includes(SNAPSHOT_GONE), q(state));
      const figures = await evaluate(`[...document.querySelectorAll('[data-basis="approved"] [data-computed]')].map((li) =>
        [li.dataset.computed, li.textContent])`);
      check("16. the figures that rest on it are withheld, each with its reason in its place",
        same(figures, [["basket", FIGURE_GONE], ["split", FIGURE_GONE]]), q(figures));
      check("16. the rest of the page renders: every link, the forms, Since your reading, the bases and the history",
        (await count("[data-links] > li.ch-link")) === LINK_IDS.length &&
        (await count('[data-section="review"] [data-form="review"]')) === 1 &&
        (await count('[data-section="follow-up"] [data-form="note"]')) === 1 &&
        (await count('[data-section="since"] [data-since]')) === 1 && (await count("[data-bases] > div")) === 3 &&
        (await count('[data-history="valid"]')) === 1 && (await sideOf("basket", "now"))?.figure !== null);
      // Review Focus 5: one chain's version file edited by hand refuses that chain only.
      await blank();
      const bytes = readFileSync(versionFile(rootA));
      writeFileSync(versionFile(rootA), bytes.toString("utf8").replace(CHAIN_TITLE, `${CHAIN_TITLE}, edited by hand`));
      try {
        await open("/events/chains");
        const index = await waitFor(chainsReady, 15000) && await evaluate(`({
          refused: [...document.querySelectorAll("[data-refused-chain]")].map((li) => [li.dataset.refusedChain,
            li.querySelector(".desk-problem").textContent.startsWith("This chain was not read: ")]),
          fuels: document.querySelectorAll('[data-domain="fuels"] li[data-chain-row]').length,
          copper: [...document.querySelectorAll('[data-domain="copper"] li[data-copper-chain]')].map((li) => li.dataset.chainRow) })`);
        check("16. an edited version file refuses that chain only: the Chains index says so and still lists the copper chains",
          same(index, { refused: [[CHAIN, true]], fuels: 0, copper: [COPPER_CHAIN] }), q(index));
        const desk = await openDesk();
        check("16. the Desk still renders, and lists the refused chain as one that cannot be verified now", desk &&
          same(await generalRows(), [{ title: CHAIN, waiting: "the chain cannot be verified now" }]) &&
          (await count(threadRow(entry))) === 1 && (await count("[data-family]")) === 7, q(await generalRows()));
      } finally {
        await blank();
        writeFileSync(versionFile(rootA), bytes);
      }
      check("16. with its bytes back the chain page renders again", await openChain());
    });

  await step(18, "a server without accounts shows the pages and saves a review", async () => {
    const shown = await openChain();
    const before = chainRecords(rootA, "reviews").length;
    check("18. while the chain cannot be verified, approved cannot be chosen", shown &&
      await evaluate(`document.querySelector('[data-form="review"] input[data-status="approved"]').disabled`));
    const words = `${MARK}the pinned snapshot is gone; this needs a new version.`;
    await click('[data-form="review"] input[data-status="needs_revision"]');
    await setValue("[data-review-notes-input]", words);
    await click("[data-save-review]");
    const saved = await waitFor(`document.querySelector('[data-page="chain"]')?.dataset.approval === "needs_revision"`, 15000);
    const review = chainRecords(rootA, "reviews").length === before + 1 ? lastChainRecord(rootA, "reviews") : null;
    check("18. the review is saved as the local operator, needs revision, with its notes on the page", saved &&
      review?.status === "needs_revision" && review.notes === words && review.account.username === "operator" &&
      (await text("[data-approval-state]")) === "This version is needs revision." &&
      (await text("[data-review-notes]")) === words, q(review));
    const all = ["reviews", "readings"].flatMap((kind) => chainRecords(rootA, kind).map((name) =>
      readJson(join(recordFolder(rootA, kind), name))));
    check("18. every chain record on this server was saved by the local operator: 2 reviews and 4 readings",
      all.length === 6 && all.every((record) => record.account.username === "operator"));
  });

  await step(19, "at 375 pixels wide nothing scrolls sideways", async () => {
    await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 800, deviceScaleFactor: 2, mobile: true });
    const wide = [];
    for (const [path, ready] of [["/", deskReady], ["/events/chains", chainsReady], [CHAIN_PATH, chainReady],
      [eventPath(entry), `!!document.querySelector('#chain-analysis [data-entry-chains]')`]]) {
      await open(path);
      const loaded = await waitFor(ready, 15000);
        if (path === CHAIN_PATH && loaded) {
          check("19. an unverified chain with its pinned snapshot missing offers no exposure map",
            await evaluate(`document.querySelector('[data-chain-state="cannot_verify"]') !== null &&
              !document.querySelector("[data-ex-map]")`));
        }
      await sleep(400);
      const page = await evaluate(`document.documentElement.scrollWidth <= window.innerWidth`);
      if (!loaded || !page) wide.push(`${path} ${q({ loaded, scroll: await evaluate("document.documentElement.scrollWidth") })}`);
    }
    check("19. the Events home, Chains, the chain page and the event page fit 375 px without sideways scrolling",
      wide.length === 0, wide.join("; "));
    await open(CHAIN_PATH);
    await waitFor(chainReady, 15000);
    const stacked = await evaluate(`(() => {
      const below = (boxes) => boxes.length > 1 && boxes.every((box, at) => at === 0 ||
        box.getBoundingClientRect().top >= boxes[at - 1].getBoundingClientRect().bottom - 1);
      const pairs = [...document.querySelectorAll("[data-then-now]")];
      return { bases: below([...document.querySelectorAll("[data-bases] > div")]), pairs: pairs.length,
        thenNow: pairs.every((pair) => below([...pair.querySelectorAll("[data-side]")])) }; })()`);
    check("19. on the chain page Then and Now stack, and so do the three bases", same(stacked,
      { bases: true, pairs: 2, thenNow: true }), q(stacked));
    await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  });

  const writes = requests.filter((request) => request.method !== "GET" && request.url.startsWith(baseA))
    .map((request) => new URL(request.url).pathname.replace(/^\/api\/events\/inbox\/[^/]+\/notes$/, "/api/events/inbox/*/notes"));
  check("every write on server A was an explicit action: the notes, the reviews, the readings and one refresh",
    writes.every((path) => ["/api/events/inbox/*/notes", `/api/chains/${CHAIN}/reviews`, `/api/chains/${CHAIN}/readings`,
      "/api/desk/refresh"].includes(path)) && writes.filter((path) => path === "/api/desk/refresh").length === 1,
    q(writes));
  check("the copper chains' records were never written", !existsSync(join(rootA, "records")));
  await stopServer(serverA);

  // ============================================================== server B: accounts, its own folder
  const serverB = await startServer(rootB, [...CHAINS, "--accounts", "synthetic"]);
  await step(17, "a user session cannot read /api/chains", async () => {
    const signIn = async (username) => {
      await open("/sign-in");
      await waitFor(`!!document.querySelector(".shell-form")`, 15000);
      await setValue('.shell-form input[name="username"]', username);
      await setValue('.shell-form input[name="password"]', PASSWORDS[username]);
      await click(".shell-form button[type=submit]");
    };
    await signIn("admin");
    const admin = await waitFor(`!!document.querySelector(".admin-bar")`, 15000) &&
      await evaluate(`fetch("/api/chains").then((r) => r.status)`);
    check("17. the administrator reads the Chains index", admin === 200, String(admin));
    await evaluate(`[...document.querySelectorAll(".admin-bar button")].find((b) => b.textContent.includes("Sign out"))?.click()`);
    await waitFor(`!document.querySelector(".admin-bar")`, 15000);
    await signIn("reader-a");
    const client = await waitFor(`!!document.querySelector("main.page.client") && !document.querySelector(".admin-bar")`, 15000);
    const statuses = await evaluate(`Promise.all([${q("/api/chains")}, ${q(`/api/chains/${CHAIN}`)},
      ${q(`/api/events/inbox/${encodeURIComponent(entry)}/chains`)}].map((path) => fetch(path).then((r) => r.status)))`);
    const posted = await pagePost(`/api/chains/${CHAIN}/reviews`, "X-Second-Order-Chain", { request_id: requestId(),
      parent_review_id: null, chain_sha256: "0".repeat(64), status: "needs_revision", notes: `${MARK}a user's review.` });
    check("17. a user's session gets the Client build, and every chain read and write refuses it with 403", client &&
      same(statuses, [403, 403, 403]) && posted.status === 403 && chainRecords(rootB, "reviews").length === 0,
    q({ statuses, posted: posted.status }));
  });
  await stopServer(serverB);

  // ============================================================== server C: the reproductions, a world of its own
  await reproductions({ check, step, servers, page, browser, served: rootC });

  const outside = requests.filter(({ url }) => !url.startsWith("http://127.0.0.1:") && !url.startsWith("data:") &&
    url !== "about:blank");
  check("the page requested nothing outside the local servers", outside.length === 0, outside.map((r) => r.url).join(", "));
  check("no page threw an uncaught error", errors.length === 0, q(errors));
  browser.close();
} catch (error) {
  check("the chains browser check ran to completion", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(500);
  rmSync(root, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}

const passed = [...Array(STEPS).keys()].filter((at) => outcomes.get(at + 1) === true).length;
const failedSteps = [...Array(STEPS).keys()].map((at) => at + 1).filter((number) => outcomes.get(number) !== true);
const failedExtras = extras.filter((ok) => !ok).length;
console.log(`\nchains-check: ${passed} of ${STEPS} steps passed${failedSteps.length ? ` (not passed: ${failedSteps.join(", ")})` : ""}`
  + (failedExtras ? `; ${failedExtras} other check(s) failed` : ""));
process.exit(passed === STEPS && failedExtras === 0 ? 0 : 1);
