// Steps 20 to 22 of the chains browser check, which chains-check.mjs runs after server B: server C, the local operator
// on a third folder with a world of its own (tests/chains_browser_world.py, written when the server starts), shows the
// owner's reproduction 1 (what step 4 shows beside its cited words changes under an open draft: the save is refused
// with 409, nothing is written, the draft is kept, and after reload the chain is Evidence changed, approved on an
// earlier basis, still showing the pinned line), the Desk's Evidence changed (the member, the Analyses family and the
// chain's row), and reproduction 2 (the line step 4 cites is reworded: the page loads, Evidence changed, step 4
// changed, the history reachable). The world's edit-content edits the synthetic mechanism content, with the page open
// or between page loads. Then every write on server C is checked and server C is stopped.
import { same } from "./metals-kit.mjs";
import { CHAIN, CHAIN_TITLE, CHAINS, chainRecords, FIRST_JUDGMENTS, LINK_IDS, MARK, NEEDS_APPROVAL, NO_APPROVAL, q }
  from "./chains-kit.mjs";

// What step 4 shows beside its cited words, and the words it cites, as the server and the page word their change
// (tests/test_chain_conditions.py, second_order/chain_compare.py, frontend/src/chains.ts).
const PINNED_CHANGES_WHEN = "Simulated: the refining condition reverses.";
const NEW_CHANGES_WHEN = "Simulated: the refining condition turns the other way.";
const CONTEXT_REASON = "What step 4 shows beside the words it cites is no longer as pinned in Simulated: the refining "
  + "driver: what changes the driver";
const CITED_REASON = "The words step 4 cites are no longer in Simulated: the refining driver";
const CONTEXT_LINE = "What step 4 shows beside the words it cites changed.";
const APPROVAL_LINE = "The chain's approval changed.";

/** Steps 20 to 22 on server C below the folder `served`, with the check's step runner (`check`, `step`), its review
 * servers (chains-kit.mjs reviewServers), its page helpers (pageKit) and its Chrome page (`browser`). */
export async function reproductions({ check, step, servers, page, browser, served }) {
  const { send, evaluate, waitFor, requests } = browser;
  const { blank, choose, click, count, generalRows, json, lineInput, openChain, openDesk, picks, setValue, since, text,
    texts } = page;
  const world = (...args) => servers.world(served, "edit-content", "--change", ...args);
  const firstJudgments = FIRST_JUDGMENTS;

  await send("Network.clearBrowserCookies");  // Server B's session stays with server B.
  const fromC = requests.length;  // Only what the page sends from here on can be a write on server C.
  const serverC = await servers.start(served, CHAINS);
  const baseC = servers.base();
  const chainState = () => evaluate(`(() => { const page = document.querySelector('[data-page="chain"]');
    return { state: page.dataset.state, approval: page.dataset.approval, pill: document.querySelector(".ch-state .ch-pill").textContent,
      approvalText: document.querySelector("[data-approval-state]")?.textContent ?? null,
      reasons: [...document.querySelectorAll("[data-reason]")].map((r) => r.textContent) }; })()`);
  const assumesOf = (link) => texts(`li[data-link="${link}"] .ch-tri > div:nth-child(2) dd .ch-line`);
  await step(20, "reproduction 1: what step 4 shows changes under an open draft: 409, nothing written, the draft kept; "
    + "after reload Evidence changed, the approval on an earlier basis, the pinned line shown", async () => {
    let shown = await openChain();
    await click('[data-form="review"] input[data-status="approved"]');
    await setValue("[data-review-notes-input]", `${MARK}approved before the content changes.`);
    await click("[data-save-review]");
    const approved = shown && await waitFor(`document.querySelector('[data-page="chain"]')?.dataset.approval === "approved"
      && !!document.querySelector('[data-form="reading"]')`, 15000);
    const line = `${MARK}a reading drafted before what step 4 shows changed.`;
    await choose(firstJudgments);
    await setValue(lineInput, line);
    check("20. the chain is approved and a reading is drafted on the page, not saved", approved &&
      chainRecords(served, "reviews").length === 1 && chainRecords(served, "readings").length === 0 &&
      same(await picks(), firstJudgments)
      && (await evaluate(`document.querySelector(${q(lineInput)}).value`)) === line);
    world("changes-when");  // With the page and its draft still open.
    const mark = requests.length;
    await click("[data-save-reading]");
    const boxed = await waitFor(`document.querySelectorAll("[data-basis-changed] [data-basis-changes] li").length > 0`,
      15000);
    const box = await evaluate(`(() => { const box = document.querySelector("[data-basis-changed]");
      return box && { said: box.querySelector("p b")?.textContent, changes: [...box.querySelectorAll("[data-basis-changes] li")]
        .map((li) => li.textContent) }; })()`);
    check("20. Save reading is refused (409): the server's sentence, and the change box lists what step 4 shows and "
      + "the approval as changed", boxed && same(box, { said: NO_APPROVAL, changes: [CONTEXT_LINE, APPROVAL_LINE] }),
      q(box));
    const names = (await json(`/api/chains/${CHAIN}`)).exposures.map((exposure) => exposure.name);
    const kept = await texts("[data-kept-draft] li");
    check("20. the draft is kept, word for word, beside the closed form", same(kept, [
      ...names.map((name) => `${name}: short term holds, long term not sure`), `Your line: ${line}`]) &&
      (await text("[data-reading-closed]")) === `${NEEDS_APPROVAL} Your draft is kept.`, q(kept));
    check("20. no reading was written: one POST was sent and no record exists", since(mark, "POST", "/readings") === 1
      && chainRecords(served, "readings").length === 0, q({ posts: since(mark, "POST", "/readings") }));
    shown = await openChain();
    const state = await chainState();
    check("20. after reload the chain shows Evidence changed, its reason naming what step 4 shows, and the approval is "
      + "no longer current: approved on an earlier basis", shown && same(state, { state: "evidence_changed",
      approval: "approved_earlier_basis", pill: "Evidence changed",
      approvalText: "This version is approved on an earlier basis.", reasons: [CONTEXT_REASON] }), q(state));
    const assumes = await assumesOf("run-rates");
    check("20. step 4's Assumes still shows the pinned \"Changes when:\" line, never the new one",
      assumes[0] === `Changes when: ${PINNED_CHANGES_WHEN}` && !assumes.some((one) => one.includes(NEW_CHANGES_WHEN)),
      q(assumes));
  });

  await step(21, "the Desk: the chain's member reads Evidence changed under Analyses, which is not Cannot be verified, "
    + "and the chain's row says the evidence changed", async () => {
    const shown = await openDesk();
    const member = await evaluate(`(() => { const li = document.querySelector('[data-family="analyses"] [data-member="general-chain:${CHAIN}"]');
      return li && { state: li.dataset.memberState, tag: li.querySelector(".desk-tag").textContent,
        lines: [...li.querySelectorAll("p.desk-meta")].map((p) => p.textContent) }; })()`);
    const desk = CONTEXT_REASON.charAt(0).toLowerCase() + CONTEXT_REASON.slice(1);  // As the Desk embeds a reason.
    check("21. the general chain's member is Evidence changed, and says what changed", shown
      && member?.state === "evidence_changed" && member.tag === "Evidence changed"
      && member.lines.includes(`Evidence changed: ${desk}.`)
      && !member.lines.some((one) => one.startsWith("Cannot be verified") || one.startsWith("Newer data is")),
      q(member));
    const family = await evaluate(`(() => { const li = document.querySelector('[data-family="analyses"]');
      return li && { state: li.dataset.familyState, held: li.querySelector("[data-held-state]")?.dataset.heldState ?? null,
        word: li.querySelector("[data-held-state] strong")?.textContent ?? null }; })()`);
    check("21. the Analyses family reads Evidence changed, given by the chain, and not Cannot be verified",
      same(family, { state: "evidence_changed", held: "evidence_changed", word: "Evidence changed" }), q(family));
    check("21. the chain's row in Follow-ups says the evidence changed", same(await generalRows(),
      [{ title: CHAIN_TITLE, waiting: "the chain's evidence changed" }]), q(await generalRows()));
  });

  await step(22, "reproduction 2: the line step 4 cites is reworded: the page still loads, Evidence changed, step 4 "
    + "changed in plain words, the history reachable", async () => {
    await blank();
    world("restore");  // Reproduction 2 stands on its own, from Available.
    const restored = await openChain() && await chainState();
    check("22. with the content as pinned again the chain is Available and its approval current", restored &&
      restored.state === "available" && restored.approval === "approved", q(restored));
    await blank();
    world("direction");
    const shown = await openChain();
    const state = await chainState();
    const served200 = (await fetch(`${baseC}/api/chains/${CHAIN}`)).status;
    check("22. the chain page still loads, every link shown, and the chain is not refused", shown && served200 === 200
      && (await count("[data-links] > li.ch-link")) === LINK_IDS.length, String(served200));
    check("22. the chain is Evidence changed, its reason naming the words step 4 cites", same(
      { state: state.state, pill: state.pill, reasons: state.reasons, approval: state.approval },
      { state: "evidence_changed", pill: "Evidence changed", reasons: [CITED_REASON],
        approval: "approved_earlier_basis" }), q(state));
    const step4 = await evaluate(`(() => { const li = document.querySelector('li[data-link="run-rates"]');
      return li && { step: li.dataset.step, rests: li.querySelector(".ch-tri > div:first-child dd .ch-meta")?.textContent }; })()`);
    check("22. step 4's state reads in plain words as changed", same(step4, { step: "4", rests: "(changed)" }),
      q(step4));
    const history = await evaluate(`(() => { const box = document.querySelector('#history [data-history="valid"]');
      return box && { versions: [...box.querySelectorAll("li[data-version]")].map((li) => li.dataset.version),
        reviews: box.querySelectorAll("li[data-review]").length }; })()`);
    check("22. the history panel is still reachable, with the version and the review", same(history,
      { versions: ["1"], reviews: 1 }), q(history));
  });

  const writesC = requests.slice(fromC)
    .filter((request) => request.method !== "GET" && new URL(request.url).origin === baseC)
    .map((request) => new URL(request.url).pathname);
  check("every write on server C was an explicit action: one review and the one refused reading", same(writesC,
    [`/api/chains/${CHAIN}/reviews`, `/api/chains/${CHAIN}/readings`]), q(writesC));
  await servers.stop(serverC);
}
