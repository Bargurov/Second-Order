// What the pages show, for the event follow-up browser check (event-follow-check.mjs): the Events home's SYNTHETIC
// event, its follow-up section, My tracking, Close… and the tab's kept words, each read from a tab of
// event-follow-tabs.mjs, and the few owner actions the check repeats (Close… with words, a note typed into its form).
// Not a check.
import { sleep } from "./metals-kit.mjs";

const q = JSON.stringify;
export const EVENT = "synthetic-home-event";
export const S = "section#follow";
export const FEED_ROW = `li[data-home-item="event:${EVENT}"]`;
export const TRACK_ROW = `#desk-tracking li[data-waiting="event"][data-thread="manual_event:${EVENT}"]`;
export const DRAFT = `second-order:event-follow-draft:${EVENT}`;  // eventFollowDraft.ts: this tab's kept words.

export const pageReady = (version) => `!!document.querySelector('article.me-page[data-version="${version}"]')
  && document.querySelector(${q(S)})?.dataset.followState === "ready"`;
export const HOME = `!!document.querySelector("#desk-tracking") && !!document.querySelector(${q(FEED_ROW)})`;
/** The follow-up section: its offer and thread, its lines, records, openers, kept words and the note form. */
export const sectionOf = (t) => t.evaluate(`(() => { const s = document.querySelector(${q(S)}); if (!s) return null;
  const words = (e) => e?.textContent.replace(/\\s+/g, " ").trim() ?? null;
  const form = s.querySelector('form[data-form="event-note"]'); const field = form?.querySelector('textarea[data-field="text"]');
  const box = field?.getBoundingClientRect(); const latest = s.querySelector("a[data-open-latest]");
  return { offer: s.dataset.offer ?? null, thread: s.dataset.threadState ?? null, line: words(s.querySelector("p[data-thread]")),
    updatedAfter: words(s.querySelector("[data-updated-after-closing]")),
    openers: [...s.querySelectorAll("button[data-open-form]")].map((b) => b.dataset.openForm + ":" + b.textContent.trim()),
    close: !!s.querySelector("button[data-close]"), closeForm: !!s.querySelector("form[data-close-form]"),
    saved: words(s.querySelector("[data-note-saved]")),
    records: [...s.querySelectorAll("li[data-record]")].map((li) => ({ kind: li.dataset.recordKind,
      version: words(li.querySelector("[data-record-version]")),
      words: words(li.querySelector("[data-note-text], [data-closing-words]")) })),
    changed: words(s.querySelector("[data-changed]")), reload: s.querySelector("a[data-reload]")?.getAttribute("href") ?? null,
    restored: words(s.querySelector("[data-restored-line]")), discard: !!s.querySelector("button[data-discard-words]"),
    keptWords: [...s.querySelectorAll("[data-kept-words]")].map((k) => ({ kind: k.dataset.keptWords,
      line: words(k.querySelector("[data-restored-line]")), why: words(k.querySelector("[data-kept-why]")),
      fields: Object.fromEntries([...k.querySelectorAll("textarea[data-kept-field]")].map((f) =>
        [f.dataset.keptField, { value: f.value, readOnly: f.readOnly }])),
      discard: !!k.querySelector("button[data-discard-words]") })),
    latestOnly: words(s.querySelector("[data-latest-only]")),
    openLatest: latest ? { text: words(latest), href: latest.getAttribute("href") } : null,
    buttons: s.querySelectorAll("button").length, forms: s.querySelectorAll("form").length,
    form: form ? { kind: form.dataset.formKind, heading: words(form.querySelector("h3")),
      once: words(form.querySelector("[data-saved-once]")), save: words(form.querySelector("button[data-save]")),
      restored: words(form.querySelector("[data-restored-line]")),
      words: field?.value ?? null, readOnly: field?.readOnly ?? null, focused: document.activeElement === field,
      fields: Object.fromEntries([["text", "text"], ["question", "question"], ["expectation", "expectation"],
        ["checkBy", "check-by"]].map(([key, name]) => [key, form.querySelector('[data-field="' + name + '"]')?.value ?? null])),
      inView: !!box && box.top >= 0 && box.bottom <= innerHeight, message: words(form.querySelector("[data-note-message]")) }
      : null }; })()`);
/** My tracking: the Updated group, the event's open row, a Basis changed row for it and the closings' versions. */
export const trackingOf = (t) => t.evaluate(`(() => { const area = document.querySelector("#desk-tracking"); if (!area) return null;
  const words = (e) => e?.textContent.replace(/\\s+/g, " ").trim() ?? null;
  const group = area.querySelector('ul[data-track-group="updated"]'); const row = area.querySelector(${q(TRACK_ROW)});
  const later = [...area.querySelectorAll('[data-track-empty], li[data-track="due"], #desk-open-follow-ups')];
  return { group: group ? { name: words(group.previousElementSibling), above: later.every((e) =>
      group.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING) } : null,
    updated: [...area.querySelectorAll('li[data-track="updated"]')].map((li) => { const title = li.querySelector(".desk-track-title a");
      const reopen = li.querySelector("a[data-reopen]"); return { key: li.dataset.trackKey, title: words(title),
        href: title?.getAttribute("href") ?? null, line: words(li.querySelector("[data-updated-line]")),
        reopen: words(reopen), reopenHref: reopen?.getAttribute("href") ?? null }; }),
    open: row ? { basis: words(row.querySelector("[data-basis-line]")), close: !!row.querySelector("button[data-close]") } : null,
    basisChanged: !!area.querySelector('li[data-track="changed"][data-track-key="event:${EVENT}:basis"]'),
    closed: [...area.querySelectorAll("li[data-closing] [data-closed-version]")].map(words),
    saved: words(area.querySelector("[data-closing-saved]")) }; })()`);
/** Close… in `scope` once it was opened: the version it took, its words and what it offers. */
export const closeOf = (t, scope) => t.evaluate(`(() => { const s = document.querySelector(${q(scope)});
  const field = s?.querySelector('textarea[data-field="closing"]');
  return { origin: s?.querySelector("[data-event-close]")?.dataset.eventClose ?? null, words: field?.value ?? null,
    readOnly: field?.readOnly ?? null, why: s?.querySelector("[data-close-held-why]")?.textContent.trim() ?? null,
    again: !!s?.querySelector("button[data-close-again]"), confirm: !!s?.querySelector("button[data-confirm-close]"),
    submit: !!s?.querySelector('form[data-close-form] button[type="submit"]'),
    messages: [...(s?.querySelectorAll("form[data-close-form] .desk-message") ?? [])].map((p) => p.textContent.trim()) };
  })()`);
export const feedPlace = (t) => t.evaluate(`(() => { const rows = [...document.querySelectorAll("li[data-home-item]")]
    .filter((li) => !li.closest("#home-older")); const at = rows.findIndex((li) => li.matches(${q(FEED_ROW)}));
  return { at, updated: rows[at]?.querySelector("[data-updated]")?.textContent.replace(/\\s+/g, " ").trim() ?? null,
    tag: rows[at]?.querySelector("[data-updated] .home-tag")?.textContent.trim() ?? null }; })()`);
/** On a phone My tracking sits behind its one-line strip: open it, as the owner would; returns the strip's line. */
export const openStrip = (t) => t.evaluate(`(() => { const strip = document.querySelector("button[data-tracking-strip]");
  if (!strip) return null; if (strip.getAttribute("aria-expanded") !== "true") strip.click();
  return strip.textContent.replace(/[▸▾]/g, "").replace(/\\s+/g, " ").trim(); })()`);
export const openFolds = async (t) => {
  await t.evaluate(`document.querySelectorAll("#desk-tracking details").forEach((d) => { d.open = true; })`);
  await sleep(200);
};
/** Open Close… in `scope` and type `words`, leaving them unsent. */
export async function writeClosing(t, scope, words) {
  await t.click(`${scope} button[data-close]`);
  await t.waitFor(`!!document.querySelector(${q(`${scope} textarea[data-field="closing"]`)})`);
  await t.focus(`${scope} textarea[data-field="closing"]`);
  await t.type(words);
}
/** Close… in `scope` with `words`, through the confirmation, waiting for nothing after "Yes, close it" (or stopping at
 * the confirmation when `confirm` is false). */
export async function closeWith(t, scope, words, confirm = true) {
  await writeClosing(t, scope, words);
  await t.click(`${scope} form[data-close-form] button[type="submit"]`);
  await t.waitFor(`!!document.querySelector(${q(`${scope} button[data-confirm-close]`)})`);
  if (confirm) await t.click(`${scope} button[data-confirm-close]`);
}
/** Open the note form with `opener` and type `words` into its note field. */
export async function openNote(t, opener, words) {
  await t.click(`${S} button[data-open-form="${opener}"]`);
  await t.waitFor(`!!document.querySelector(${q(`${S} form[data-form="event-note"] textarea[data-field="text"]`)})`);
  await t.focus(`${S} textarea[data-field="text"]`);
  await t.type(words);
}
export const savedNote = (words) => `!!document.querySelector(${q(S)}) && !document.querySelector(${q(`${S} form[data-form="event-note"]`)})
  && [...document.querySelectorAll(${q(`${S} [data-note-text]`)})].some((p) => p.textContent.trim() === ${q(words)})`;
/** The tab's kept words for the event (sessionStorage), parsed, or null. */
export const keptOf = async (t) => JSON.parse(await t.evaluate(`sessionStorage.getItem(${q(DRAFT)})`) ?? "null");
/** Set a field's value as typing would (a date field takes no inserted text). */
export const setValue = (t, selector, value) => t.evaluate(`(() => { const e = document.querySelector(${q(selector)});
  if (!e) return false; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(e, ${q(value)});
  e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true }));
  return true; })()`);
