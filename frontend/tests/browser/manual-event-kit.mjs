// The page readers of manual-event-check.mjs: each reads what the home, the event page or Fuels shows now, through one
// DevTools evaluate, and checks nothing itself. Kept apart so the check stays readable.
const q = JSON.stringify;

/** The readers, bound to the check's `evaluate` (metals-kit.mjs startChrome). */
export function pageReaders(evaluate) {
  /** Every row of the home: its id, whether it lies under Older events, and its headline. */
  const homeRows = () => evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) => ({
    id: li.dataset.homeItem, older: li.closest("#home-older") !== null,
    title: li.querySelector("[data-headline]")?.textContent.replace(/\\s*↗\\s*$/, "").trim() ?? null }))`);
  /** The report lines inside `scope` (the event's row or the event page), each with its parts. */
  const linesOf = (scope) => evaluate(`[...document.querySelectorAll(${q(`${scope} li[data-member]`)})].map((li) => ({
    id: li.dataset.member, role: li.dataset.memberRole, state: li.dataset.memberState,
    match: li.hasAttribute("data-member-match"), why: li.querySelector("[data-member-match-why]")?.textContent.trim() ?? null,
    triage: !!li.querySelector("input[data-triage]"), triageOn: !(li.querySelector("input[data-triage]")?.disabled ?? true),
    analyze: !!li.querySelector("button[data-analyze]"),
    open: li.querySelector("a[data-open-report]")?.getAttribute("href") ?? null,
    follow: li.querySelector("a[data-follow]")?.getAttribute("href") ?? null,
    credit: li.querySelector("[data-credit]")?.textContent.trim() ?? null,
    cannot: li.querySelector("[data-cannot-verify]")?.textContent.trim() ?? null,
    also: [...li.querySelectorAll("p[data-also] a")].map((a) => ({ name: a.textContent.replace(/\\s*↗\\s*$/, "").trim(),
      href: a.getAttribute("href"), target: a.getAttribute("target"), inEvent: a.hasAttribute("data-also-member") })),
    alsoMatch: li.querySelector("mark[data-also-match]")?.textContent.replace(/\\s*↗\\s*$/, "").trim() ?? null,
    alsoWhy: li.querySelector("p[data-also] .home-also-why")?.textContent.trim() ?? null }))`);
  const clickLine = (scope, id, part) => evaluate(`(() => { const line = [...document.querySelectorAll(${q(`${scope} li[data-member]`)})]
    .find((li) => li.dataset.member === ${q(id)}); const e = line?.querySelector(${q(part)}); if (!e) return false;
    e.click(); return true; })()`);
  /** The focused element: the report line it sits in, whether it is that line's Analyze and whether the line is in view. */
  const focusedLine = () => evaluate(`(() => { const e = document.activeElement; const li = e?.closest("li[data-member]");
    if (!li) return { tag: e?.tagName ?? null, member: null };
    const box = li.getBoundingClientRect();
    return { member: li.dataset.member, analyze: e.matches("button[data-analyze]"),
      inView: box.top >= 0 && box.top < window.innerHeight && box.bottom > 0,
      row: li.closest("li[data-home-item]")?.dataset.homeItem ?? null, older: li.closest("#home-older") !== null }; })()`);
  const backLink = () => evaluate(`(() => { const a = document.querySelector("a.analyze-back");
    return a ? { text: a.textContent.trim(), href: a.getAttribute("href") } : null; })()`);
  /** Everything an element holds: its text nodes, hidden ones too, and every attribute value. */
  const shownOf = (selector) => evaluate(`(() => { const root = document.querySelector(${q(selector)}); if (!root) return null;
    const texts = [], walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) texts.push(walk.currentNode.nodeValue);
    return { text: texts.join(" \\n "), attributes: [root, ...root.querySelectorAll("*")].flatMap((e) => [...e.attributes]
      .map((a) => ({ name: a.name, value: a.value }))) }; })()`);
  /** The Fuels tiles (prices, then weekly) and the mark each carries. */
  const tiles = () => evaluate(`[...document.querySelectorAll("ul.fu-tiles > li[data-tile], ul.fw-tiles > li[data-tile]")]
    .map((li) => { const m = li.querySelector(".fu-cited-mark"); return { tile: li.dataset.tile,
      weekly: li.classList.contains("fw-tile"), mark: m ? { state: m.dataset.cited, version: m.dataset.citedVersion,
        observed: m.dataset.citedObserved, text: m.textContent.trim() } : null }; })`);
  const bar = () => evaluate(`(() => { const nav = document.querySelector("nav.fu-event-bar"); if (!nav) return null;
    const a = nav.querySelector("a"); return { event: nav.dataset.eventBar, version: nav.dataset.eventVersion,
      text: a?.textContent.trim() ?? null, href: a?.getAttribute("href") ?? null }; })()`);
  const marks = () => evaluate(`document.querySelectorAll(".fu-cited-mark").length`);
  /** On Fuels opened from the event at `#anchor`: whether the bar's link is wholly in the viewport, whether the page
   * moved to the part, and where the part's top lies against the bottom of the sticky section nav (not hidden under it). */
  const wayBack = (anchor) => evaluate(`(() => { const a = document.querySelector("nav.fu-event-bar a");
    const part = document.getElementById(${q(anchor)}), nav = document.querySelector("nav.fu-sections");
    if (!a || !part || !nav) return null; const box = a.getBoundingClientRect(), top = part.getBoundingClientRect().top;
    return { inView: box.height > 0 && box.top >= 0 && box.bottom <= innerHeight, moved: scrollY > 0,
      clear: top >= nav.getBoundingClientRect().bottom - 1 && top < innerHeight / 2, top: Math.round(top),
      nav: Math.round(nav.getBoundingClientRect().bottom), bar: [Math.round(box.top), Math.round(box.bottom)] }; })()`);
  const inViewOn = (found) => !!found && found.inView && found.moved && found.clear;
  /** The shown targets matched by `selector` under 44 px: buttons and links in height, checkbox areas in both sides. */
  const small = (selector) => evaluate(`[...document.querySelectorAll(${q(selector)})]
    .filter((e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden").map((e) => {
      const box = e.getBoundingClientRect(); const square = e.matches(".home-check");
      return { what: e.matches(".home-check") ? "checkbox" : Object.keys(e.dataset).join(",") || e.className || e.tagName,
        text: e.textContent.trim().slice(0, 24), w: Math.round(box.width), h: Math.round(box.height), square }; })
    .filter((one) => one.h < 44 || (one.square && one.w < 44))`);
  const counted = (selector) => evaluate(`[...document.querySelectorAll(${q(selector)})]
    .filter((e) => e.getClientRects().length > 0).length`);
  return { homeRows, linesOf, clickLine, focusedLine, backLink, shownOf, tiles, bar, marks, wayBack, inViewOn, small,
    counted };
}
