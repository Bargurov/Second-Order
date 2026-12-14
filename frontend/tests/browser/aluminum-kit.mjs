// Plumbing for the aluminium page's browser check (aluminum-check.mjs): the review server with --aluminum, real mouse
// taps, the accessibility names of the page's controls, what the page shows (every text node, hidden ones too, and every
// attribute value), and the segmented screenshots. Nothing here checks the page itself.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { freePort, sleep } from "./metals-kit.mjs";

export const q = JSON.stringify;
export const NOT_TO_SCALE = "Cannot be drawn to scale: the rule's source did not verify.";
export const AI_DRAFT = "AI draft, awaiting your review";
export const PARTS = ["bauxite", "alumina", "aluminum", "electricity", "stages", "scrap"];
export const SEGMENT = 2400;

/** The review server with `--aluminum mode` (none: the flag left out) and any further `args` below `served`; resolves
 * to its base once the aluminium route answers (any status), and fails by name if the server exits first. */
export async function startServer({ python, repo, served, children, args: extra = [] }, mode) {
  const port = await freePort();
  const args = [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    ...(mode ? ["--aluminum", mode] : []), ...extra];
  const child = spawn(python, args, { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(child);
  let exited = false;
  child.on("exit", () => { exited = true; });
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300 && !exited; i++) {
    try { if ((await fetch(`${base}/api/metals/aluminum`)).status !== 404) return base; } catch { /* starting */ }
    await sleep(200);
  }
  throw new Error(`The review server (--aluminum ${mode ?? "none"}) did not start.`);
}
export const replyOf = async (base) => (await fetch(`${base}/api/metals/aluminum`)).json();

/** A real mouse tap at the centre of the first visible match of `selector` (scrolled into view); the element that
 * answers at that point is reported so an overlapped control shows as a failed tap. */
export async function tap({ send, evaluate }, selector) {
  const at = await evaluate(`(() => { const e = [...document.querySelectorAll(${q(selector)})]
    .find((x) => x.getClientRects().length > 0); if (!e) return null;
    e.scrollIntoView({ block: "center", inline: "nearest" }); const r = e.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2, top = document.elementFromPoint(x, y);
    return { x, y, hit: top === e || e.contains(top) }; })()`);
  if (!at) return { found: false, hit: false };
  await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: at.x, y: at.y });
  await send("Input.dispatchMouseEvent", { type: "mousePressed", x: at.x, y: at.y, button: "left", clickCount: 1 });
  await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: at.x, y: at.y, button: "left", clickCount: 1 });
  await sleep(120);
  return { found: true, hit: at.hit };
}

/** The accessibility node of every control inside `root` (default: the aluminium page), one DevTools call each. An
 * element the tree does not hold (display: none) answers ignored. */
export async function controlNamesIn(send, selector = "article[data-aluminum]") {
  const { root } = await send("DOM.getDocument", { depth: 0 });
  const { nodeIds } = await send("DOM.querySelectorAll", { nodeId: root.nodeId,
    selector: `${selector} :is(a[href], button, input, select, textarea, summary, [tabindex])` });
  const controls = [];
  for (const nodeId of nodeIds) {
    let node = {};
    try { node = (await send("Accessibility.getPartialAXTree", { nodeId, fetchRelatives: false })).nodes[0] ?? {}; }
    catch { /* not in the tree */ }
    const { object } = await send("DOM.resolveNode", { nodeId });
    const where = await send("Runtime.callFunctionOn", { objectId: object.objectId, returnByValue: true,
      functionDeclaration: `function () { return { inWide: !!this.closest(".al-wide"), cls: this.className?.baseVal ?? this.className,
        part: this.dataset.part ?? null }; }` });
    controls.push({ role: String(node.role?.value ?? ""), name: String(node.name?.value ?? "").trim(),
      ignored: node.ignored !== false, ...where.result.value });
  }
  return controls;
}

/** Everything the page holds now: every text node (hidden ones too) and every attribute value. */
/** Drawing coordinates (an SVG's own viewBox, path, positions and sizes) are layout, not words: a drawing's 1080 units
 * wide is not a figure the page shows. Every other attribute value of every element is scanned. */
export const GEOMETRY = ["viewBox", "d", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "r", "rx", "ry", "width", "height",
  "transform", "patternTransform", "points", "stroke-width", "stroke-dasharray"];
export const shownScript = `(() => { const page = document.querySelector("article[data-aluminum]"); const texts = [];
  const walk = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) texts.push(walk.currentNode.nodeValue);
  return { text: texts.join(" \\n "), attributes: [page, ...page.querySelectorAll("*")].flatMap((e) => [...e.attributes]
    .filter((a) => !(e.closest("svg") && ${JSON.stringify(GEOMETRY)}.includes(a.name))).map((a) => ({ name: a.name, value: a.value }))) }; })()`;
export const openFolds = `(() => { const all = [...document.querySelectorAll("article[data-aluminum] details")];
  all.forEach((d) => { d.open = true; }); return all.length; })()`;
export const noSideways = `document.documentElement.scrollWidth <= document.documentElement.clientWidth`;

/** Screenshots of the page, each a segment of the viewport's height (at most SEGMENT px), scrolled in turn. */
export async function shoot(folder, name, { send, evaluate }) {
  mkdirSync(folder, { recursive: true });
  const { height, view } = await evaluate(`({ height: document.documentElement.scrollHeight, view: window.innerHeight })`);
  const step = Math.min(view, SEGMENT);
  for (let y = 0, n = 1; y < height; y += step, n++) {
    await evaluate(`window.scrollTo(0, ${y}); true`);
    await sleep(250);
    const image = await Promise.race([send("Page.captureScreenshot", { format: "png" }),
      sleep(60000).then(() => { throw new Error(`screenshot ${name} ${n} did not answer in 60 s`); })]);
    writeFileSync(join(folder, `${name}-${n}.png`), Buffer.from(image.data, "base64"));
  }
  await evaluate(`window.scrollTo(0, 0); true`);
}
