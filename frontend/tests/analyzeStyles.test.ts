// The Analyze an event page is styled by what it loads itself: every class its own parts use (the page, the form and
// the drafts) that a stylesheet defines is defined in a sheet those parts import, or in the global styles.css. None is
// borrowed from another page's sheet (as the form once borrowed .intake-origin from the Event Inbox's inbox.css), so a
// direct open never depends on what another page happened to load. State modifiers (is-*) are styled with their block
// and are left out.
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";

const SRC = new URL("../src/", import.meta.url);
const PARTS = ["pages/AnalyzePage.tsx", "components/EventIntake.tsx", "components/DraftReview.tsx"];
const read = (path: string) => readFileSync(new URL(path, SRC), "utf8");

/** The class names a component writes in className, from plain strings, template heads and quoted alternatives. */
function classesOf(text: string): Set<string> {
  const found = new Set<string>();
  for (const match of text.matchAll(/className=(?:"([^"]+)"|\{`([^`]*)`\}|\{([^}]*)\})/g)) {
    const quoted = match[3] ? [...match[3].matchAll(/"([^"]+)"/g)].map((part) => part[1]).join(" ") : "";
    const words = `${match[1] ?? ""} ${(match[2] ?? "").replace(/\$\{[^}]*\}/g, " ")} ${quoted}`;
    for (const word of words.split(/\s+/)) if (/^[a-z][a-z0-9-]*$/.test(word)) found.add(word);
  }
  return found;
}

/** The class names a stylesheet's selectors name (comments removed). */
const definedIn = (sheet: string): Set<string> => new Set([...read(sheet).replace(/\/\*[\s\S]*?\*\//g, "")
  .matchAll(/\.([a-z][a-z0-9-]*)/g)].map((match) => match[1]));

test("the Analyze an event page finds every class it uses in a stylesheet it loads itself", () => {
  const own = new Set(["styles.css"]);
  const used = new Set<string>();
  for (const part of PARTS) {
    const text = read(part);
    for (const match of text.matchAll(/import "\.\.\/([A-Za-z]+\.css)"/g)) own.add(match[1]);
    for (const name of classesOf(text)) used.add(name);
  }
  assert.ok(own.has("intake.css") && own.has("analyze.css") && own.has("drafts.css"), [...own].join(", "));
  const sheets = readdirSync(SRC).filter((name) => name.endsWith(".css"));
  const defined = new Map(sheets.map((sheet) => [sheet, definedIn(sheet)]));
  const borrowed = [...used].filter((name) => !name.startsWith("is-")).sort().flatMap((name) => {
    const where = sheets.filter((sheet) => defined.get(sheet)!.has(name));
    return where.length > 0 && !where.some((sheet) => own.has(sheet)) ? [`${name} (${where.join(", ")})`] : [];
  });
  assert.deepEqual(borrowed, []);
});

test("the form's origin and replace boxes are defined in the form's own stylesheet, not the Event Inbox's", () => {
  const intake = definedIn("intake.css");
  const inbox = definedIn("inbox.css");
  for (const name of ["intake-origin", "intake-origin-head", "intake-origin-kind", "intake-origin-label",
    "intake-origin-excerpt", "intake-replace"]) {
    assert.ok(intake.has(name), `${name} is not in intake.css`);
    assert.ok(!inbox.has(name), `${name} is still in inbox.css`);
  }
});
