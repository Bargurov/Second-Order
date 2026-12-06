// Browser check of the Hormuz link-card review page (/link-cards/unctad-hormuz-2026-03-10), against
// tests/hormuz_review_browser_server.py serving copies of the two committed UNCTAD cards from a new, empty folder, with
// SYNTHETIC accounts (the owner "admin", a second administrator "admin-b", the user "reader-a") and an owner file naming
// "admin" under the synthetic public name "Synthetic Reviewer". Every decision below is a SYNTHETIC test value saved to
// that folder only, never the owner's. The numbers:
// 1. signed out, the address serves the sign-in build and the API answers 401;
// 2. the owner at 1280x900: one card at a time with its claim, path, reasoning, falsifier, figures with denominators,
//    source locators, exposures and open questions; the tabs switch by click and by the arrow keys;
// 3. the form offers only what the label allows (no verified on a hypothesis); a rejection cannot be sent without a
//    reason; evidence checked is saved, keeps the label and shows in the history;
// 4. a rejection with its reason, then a later decision: the rejection stays in the history, superseded;
// 5. a stale revision: a reason typed, the card's next version published, Save gives 409, nothing is written, the typed
//    reason and the message stay; the reload shows revision 2 and the earlier decision on an earlier revision; saving
//    again binds revision 2;
// 6. another administrator reads the page but cannot save (403); a user is served the client build (403 on the API);
//    a POST without the account binding is 428;
// 7. phone widths of 375 and 390 px: the page, its tabs and its form fit with no sideways scrolling;
// 8. the export of this session's history is complete (rejections and superseded decisions included), names only the
//    public reviewer and is the same bytes twice;
// 9. the committed tree and data/ are unchanged, only local requests are made, and no page error occurs.
//
//   cd frontend; npm run build; node tests/browser/hormuz-review-check.mjs   (SECOND_ORDER_SCREENSHOTS=<folder>)
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, freePort, same, sleep, startChrome, tree } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const ANCHOR = "unctad-hormuz-2026-03-10";
const PAGE = `/link-cards/${ANCHOR}`;
const API = `/api/link-cards/${ANCHOR}`;
const FERTILIZER = "hormuz-nitrogen-fertilizer";
const HELIUM = "hormuz-helium";
const PAGE_SENTENCE = "Each card is the assistant's draft of one possible link from the report to a product, labelled "
  + "affected or may be affected. A card is not evidence that the disruption caused anything and is not a forecast. "
  + "Your decision is recorded in the review ledger, never in the card.";
const PASSWORDS = { admin: "synthetic-admin-pass", "admin-b": "synthetic-admin-b-pass", "reader-a": "synthetic-reader-a" };
// SYNTHETIC test values, not the owner's decisions.
const CHECKED = "Synthetic test: each cited figure and passage read at its locator.";
const REASON = "Synthetic test: the strait step rests on a share of all fertilizer trade, not this region's loadings.";
const LATER = "Synthetic test: checked again after the rejection.";
const HELD = "Synthetic test: typed before the card's next version was published.";
const shots = process.env.SECOND_ORDER_SCREENSHOTS ?? null;

const root = mkdtempSync(join(tmpdir(), "second-order-hormuz-review-check-"));
const served = join(root, "served");
const decisions = join(served, "records", ANCHOR, "decisions");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(!!ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;
const recordFiles = () => (existsSync(decisions) ? readdirSync(decisions).sort() : []);
const record = (number) => JSON.parse(readFileSync(join(decisions, `${String(number).padStart(6, "0")}.json`), "utf8"));
const helper = (...args) => {
  const run = spawnSync(python, [join(repo, "tests/hormuz_review_browser_server.py"), ...args, "--root", served],
    { cwd: repo, encoding: "utf8" });
  if (run.status !== 0) throw new Error(`hormuz_review_browser_server.py ${args[0]} failed: ${run.stderr}`);
};

try {
  const committedBefore = tree(join(repo, "content", "link-cards"));
  const dataBefore = existsSync(join(repo, "data", "link-cards"));
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  children.push(spawn(python, [join(repo, "tests/hormuz_review_browser_server.py"), "serve", "--root", served, "--port",
    String(port)], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] }));
  let signedOut = null;
  for (let i = 0; i < 300 && signedOut === null; i++) {
    try { const reply = await fetch(`${base}${API}`); signedOut = reply.status; } catch { /* starting */ }
    if (signedOut === null) await sleep(200);
  }
  if (signedOut === null) throw new Error("The review server did not start.");
  check("1. signed out, the API answers 401", signedOut === 401, String(signedOut));

  const signIn = async (username) => {
    const login = await fetch(`${base}/api/session/login`, { method: "POST",
      body: JSON.stringify({ username, password: PASSWORDS[username] }),
      headers: { Origin: base, "Content-Type": "application/json", "X-Second-Order-Session": "1" } });
    const cookie = (login.headers.get("set-cookie") ?? "").split(";")[0];
    return { cookie, id: (await login.json()).user?.user_id };
  };
  const owner = await signIn("admin");
  if (!owner.cookie || !owner.id) throw new Error("The synthetic owner could not sign in.");
  const view = async (cookie = owner.cookie) => (await fetch(`${base}${API}`, { headers: { Cookie: cookie } })).json();
  const post = async (cookie, account, cardId, body) => fetch(`${base}${API}/cards/${cardId}/decisions`, {
    method: "POST", body: JSON.stringify(body), headers: { Cookie: cookie, Origin: base, "Content-Type": "application/json",
      "X-Second-Order-Hormuz-Review": "1", ...(account ? { "X-Second-Order-Account": account } : {}) } });

  const { send, evaluate, waitFor, press, type, on, requests, errors, close } =
    await startChrome({ profile: join(root, "chrome"), children });
  on(({ method }) => {
    if (method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", { accept: true }).catch(() => undefined);
  });
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  await send("Emulation.setFocusEmulationEnabled", { enabled: true });
  const desktop = () => send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1,
    mobile: false });
  await desktop();
  const ready = `!!document.querySelector('article[data-page="link-cards"] [data-card]')`;
  const load = async (path = PAGE, wait = ready) => {
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${base}${path}` });
    return waitFor(`document.readyState === "complete" && (${wait})`, 30000);
  };
  const shot = async (name) => {
    if (!shots) return;
    mkdirSync(shots, { recursive: true });
    await sleep(400);
    const image = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(shots, `${name}.png`), Buffer.from(image.data, "base64"));
  };
  const text = (selector) => evaluate(`document.querySelector(${q(selector)})?.textContent.replace(/\\s+/g, " ").trim() ?? null`);
  const count = (selector) => evaluate(`document.querySelectorAll(${q(selector)}).length`);
  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const scrollTo = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.scrollIntoView({ block: "start" }); return true; })()`);
  const focusReason = async () => { await evaluate(`document.querySelector('form[data-form="decision"] textarea').focus()`); };
  const reasonValue = () => evaluate(`document.querySelector('form[data-form="decision"] textarea').value`);
  const saveEnabled = () => evaluate(`!document.querySelector('form[data-form="decision"] button[type="submit"]').disabled`);
  const options = () => evaluate(`[...document.querySelectorAll('form[data-form="decision"] input[type="radio"]')].map((e) => e.value)`);
  const historyStates = () => evaluate(`[...document.querySelectorAll('[data-history] li[data-decision]')]
    .map((e) => [e.dataset.decision, e.dataset.state])`);
  const tabTo = (id) => click(`[data-tab=${q(id)}]`);
  const waitRecords = (n) => waitFor(`true`, 10).then(async () => {
    for (let i = 0; i < 100 && recordFiles().length < n; i++) await sleep(100);
    return recordFiles().length;
  });

  // 1. Signed out: the address serves the sign-in build, not the review page.
  await load(PAGE, `!!document.querySelector("form, [data-shell], main, #root > *")`);
  await sleep(800);
  check("1. signed out, the page address serves no review page",
    await count('article[data-page="link-cards"]') === 0 && await evaluate(`!document.body.innerText.includes(${q(PAGE_SENTENCE)})`));

  // 2. The owner, one card at a time.
  const [cookieName, cookieValue] = [owner.cookie.slice(0, owner.cookie.indexOf("=")),
    owner.cookie.slice(owner.cookie.indexOf("=") + 1)];
  await send("Network.setCookie", { name: cookieName, value: cookieValue, url: base });
  check("2. the owner's page loads", await load());
  check("2. the header sentence, verbatim", await text('[data-sentence="page"]') === PAGE_SENTENCE);
  check("2. two tabs, one card shown", same(await evaluate(`[...document.querySelectorAll("[data-tab]")].map((e) => e.dataset.tab)`),
    [FERTILIZER, HELIUM]) && await count("[data-card]") === 1 && await count(`[data-card=${q(FERTILIZER)}]`) === 1);
  check("2. the fertilizer card: claim, four steps, reasoning, falsifier", (await text(".hr-claim"))?.startsWith(
    "If shipping through the Strait of Hormuz stays disrupted") && await count("[data-step]") === 4
    && await count('section[aria-label="Conditional reasoning"] li') === 4
    && (await text('section[aria-label="Falsifier"]'))?.includes("would not hold"));
  const figureText = (id) => text(`[data-figure=${q(id)}]`);
  check("2. the urea share names its denominator, the 16 million tonnes", (await figureText("hormuz-nitrogen-urea-share-gulf-seaborne-2024")
    ?? "").includes("16 million tonnes"), await figureText("hormuz-nitrogen-urea-share-gulf-seaborne-2024"));
  check("2. the one-third share's denominator is left blank",
    (await figureText("hormuz-nitrogen-global-seaborne-share-via-hormuz") ?? "").includes("left blank"));
  check("2. CF Industries' locator and source check are shown", (await figureText("hormuz-nitrogen-cf-granular-urea-net-sales-2025")
    ?? "").includes("p. 49, Granular Urea Segment, Net sales row, 2025") && (await figureText(
    "hormuz-nitrogen-cf-granular-urea-net-sales-2025") ?? "").includes("Checked at the locator on 2026-12-06"));
  check("2. three exposures with roles and empty company figure, three open questions",
    await count("[data-exposure]") === 3 && (await text('[data-exposure="hormuz-nitrogen-company-cf-industries"]') ?? "")
      .includes("Empty: no figure in a source measures this exposure") && await count("[data-question]") === 3);
  await shot("desktop-1-fertilizer-card");
  await scrollTo('section[aria-label="Figures"]');
  await shot("desktop-2-fertilizer-figures");
  await tabTo(HELIUM);
  await waitFor(`!!document.querySelector('[data-card=${q(HELIUM)}]')`, 5000);
  check("2. a click on the helium tab shows the helium card only", await count("[data-card]") === 1
    && (await text('[data-step="hormuz-helium-step-through-the-strait"]') ?? "").includes("an open question names this step"));
  await evaluate(`document.querySelector('[data-tab=${q(HELIUM)}]').focus()`);
  await press("ArrowLeft");
  check("2. the arrow keys move between the tabs", await waitFor(`!!document.querySelector('[data-card=${q(FERTILIZER)}]')`, 5000)
    && await evaluate(`document.activeElement?.dataset.tab === ${q(FERTILIZER)}`));
  await press("ArrowRight");
  await waitFor(`!!document.querySelector('[data-card=${q(HELIUM)}]')`, 5000);
  await shot("desktop-3-helium-card");

  // 3. Only what the label allows; evidence checked saved on helium.
  check("3. a hypothesis offers evidence checked and rejected, never verified",
    same(await options(), ["evidence_checked", "rejected"]) && await count('[data-note="hypothesis"]') === 1);
  await click('form[data-form="decision"] input[value="rejected"]');
  check("3. a rejection without a reason cannot be sent", !(await saveEnabled())
    && (await text("[data-problem]")) === "A rejection needs a reason.");
  await click('form[data-form="decision"] input[value="evidence_checked"]');
  await focusReason();
  await type(CHECKED);
  check("3. evidence checked with a note can be sent", await saveEnabled());
  const heliumBefore = readFileSync(join(served, "link-cards", ANCHOR, HELIUM, "v1.json"), "utf8");
  await click('form[data-form="decision"] button[type="submit"]');
  check("3. evidence checked is saved", await waitFor(`document.querySelector('[data-history] li[data-decision]') !== null`, 10000)
    && await waitRecords(1) === 1 && record(1).decision === "evidence_checked" && record(1).label === "may_be_affected"
    && record(1).card.id === HELIUM && record(1).reviewer.public_name === "Synthetic Reviewer");
  check("3. the card file keeps its label", readFileSync(join(served, "link-cards", ANCHOR, HELIUM, "v1.json"), "utf8")
    === heliumBefore && (await view()).cards[1].label === "may_be_affected");
  check("3. the history shows it as current", same(await historyStates(), [["evidence_checked", "current"]]));

  // 4. A rejection with its reason, then a later decision: the rejection stays, superseded.
  await tabTo(FERTILIZER);
  await waitFor(`!!document.querySelector('[data-card=${q(FERTILIZER)}]')`, 5000);
  await click('form[data-form="decision"] input[value="rejected"]');
  await focusReason();
  await type(REASON);
  await click('form[data-form="decision"] button[type="submit"]');
  check("4. the rejection is saved with its reason", await waitRecords(2) === 2 && record(2).decision === "rejected"
    && record(2).reason === REASON);
  await waitFor(`document.querySelectorAll('[data-history] li[data-decision]').length === 1`, 10000);
  await click('form[data-form="decision"] input[value="evidence_checked"]');
  await focusReason();
  await type(LATER);
  await click('form[data-form="decision"] button[type="submit"]');
  check("4. a later decision supersedes it", await waitRecords(3) === 3 && record(3).supersedes === record(2).decision_id);
  await waitFor(`document.querySelectorAll('[data-history] li[data-decision]').length === 2`, 10000);
  check("4. the rejection stays in the history, superseded", same(await historyStates(),
    [["rejected", "superseded"], ["evidence_checked", "current"]])
    && (await text('[data-history] li[data-decision="rejected"]') ?? "").includes(REASON));
  await scrollTo("[data-history]");
  await shot("desktop-4-history-with-rejection");

  // 5. A stale revision: 409, nothing written, the typed reason kept; then revision 2.
  await click('form[data-form="decision"] input[value="rejected"]');
  await focusReason();
  await type(HELD);
  helper("publish-next", "--card", FERTILIZER);
  await click('form[data-form="decision"] button[type="submit"]');
  check("5. the stale save shows the 409 message", await waitFor(`(document.querySelector('form[data-form="decision"] [role="status"]')
    ?.textContent ?? "").includes("revision 2 is current")`, 10000));
  check("5. nothing was written", recordFiles().length === 3);
  check("5. the typed reason is kept", await reasonValue() === HELD);
  check("5. the reload shows revision 2, the earlier decision on an earlier revision",
    await waitFor(`(document.querySelector('[data-card] .hr-tags')?.textContent ?? "").includes("Revision 2 of 2")`, 10000)
    && same(await historyStates(), [["rejected", "superseded"], ["evidence_checked", "earlier_revision"]]));
  await scrollTo('form[data-form="decision"]');
  await shot("desktop-5-stale-revision-409");
  await click('form[data-form="decision"] button[type="submit"]');
  check("5. saving again binds revision 2", await waitRecords(4) === 4 && record(4).card.version === 2
    && record(4).reason === HELD && record(4).supersedes === record(3).decision_id);

  // 6. Nobody else saves.
  const unbound = await post(owner.cookie, null, HELIUM, { ...(await view()).cards[1].binding, decision: "rejected",
    reason: "Synthetic." });
  check("6. a POST without the account binding is 428", unbound.status === 428);
  const second = await signIn("admin-b");
  const secondView = await view(second.cookie);
  const refused = await post(second.cookie, second.id, HELIUM, { ...secondView.cards[1].binding, decision: "rejected",
    reason: "Synthetic." });
  check("6. another administrator is refused (403)", refused.status === 403 && secondView.owner.can_save === false);
  const reader = await signIn("reader-a");
  check("6. a user gets 403 from the API", (await fetch(`${base}${API}`, { headers: { Cookie: reader.cookie } })).status === 403
    && (await post(reader.cookie, reader.id, HELIUM, { decision: "rejected" })).status === 403);
  check("6. nothing was written by them", recordFiles().length === 4);
  await send("Network.setCookie", { name: cookieName, value: second.cookie.slice(second.cookie.indexOf("=") + 1), url: base });
  await load();
  check("6. the second administrator's page says only the owner saves, and Save is disabled",
    (await text('[data-owner="read-only"]') ?? "").includes("Only the owner") && !(await saveEnabled()));
  await shot("desktop-6-other-admin-read-only");
  await send("Network.setCookie", { name: cookieName, value: reader.cookie.slice(reader.cookie.indexOf("=") + 1), url: base });
  await load(PAGE, `document.readyState === "complete"`);
  await sleep(1000);
  check("6. a user is not served the review page", await count('article[data-page="link-cards"]') === 0);
  await send("Network.setCookie", { name: cookieName, value: cookieValue, url: base });

  // 7. Phone widths.
  for (const width of [375, 390]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 844, deviceScaleFactor: 2, mobile: true });
    const loaded = await load();
    const overflow = await evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
    const tabs = await evaluate(`[...document.querySelectorAll("[data-tab]")].every((e) => { const r = e.getBoundingClientRect();
      return r.left >= 0 && r.right <= document.documentElement.clientWidth + 0.5; })`);
    const wide = await evaluate(`[...document.querySelectorAll('article[data-page="link-cards"] *')].filter((e) =>
      e.getBoundingClientRect().right > document.documentElement.clientWidth + 1).map((e) => e.tagName + "." + e.className).slice(0, 3)`);
    check(`7. ${width} px: loads, no sideways scrolling, tabs fit`, loaded && overflow <= 0 && tabs && wide.length === 0,
      `overflow ${overflow}, ${q(wide)}`);
    if (width === 390) {
      await shot("phone-1-top");
      await scrollTo('section[aria-label="Figures"]');
      await shot("phone-2-figures");
      await tabTo(HELIUM);
      await waitFor(`!!document.querySelector('[data-card=${q(HELIUM)}]')`, 5000);
      await scrollTo('section[aria-label="Exposures"]');
      await shot("phone-3-helium-exposures");
      await scrollTo('form[data-form="decision"]');
      await shot("phone-4-form-and-history");
    }
  }
  await desktop();

  // 8. The export of this session's history.
  const first = join(root, "export-1.json");
  const again = join(root, "export-2.json");
  helper("export", "--out", first);
  helper("export", "--out", again);
  const exported = JSON.parse(readFileSync(first, "utf8"));
  check("8. the export holds every decision, the rejection and the superseded ones included",
    exported.decision_count === 4 && same(exported.decisions.map((d) => [d.card.id, d.card.version, d.decision]),
      [[HELIUM, 1, "evidence_checked"], [FERTILIZER, 1, "rejected"], [FERTILIZER, 1, "evidence_checked"],
        [FERTILIZER, 2, "rejected"]]) && exported.decisions[1].superseded_by === exported.decisions[2].decision_id);
  const exportText = readFileSync(first, "utf8");
  check("8. it names the public reviewer and no account", exportText.includes("Synthetic Reviewer")
    && !exportText.includes(owner.id) && !exportText.includes("user_id") && !exportText.includes("username"));
  check("8. the same history gives the same bytes", readFileSync(first).equals(readFileSync(again)));
  if (shots) writeFileSync(join(shots, "export-example.json"), readFileSync(first));

  // 9. Nothing else changed.
  check("9. the committed cards are unchanged", same(tree(join(repo, "content", "link-cards")), committedBefore));
  check("9. data/link-cards is untouched", existsSync(join(repo, "data", "link-cards")) === dataBefore);
  const foreign = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("about:") && !r.url.startsWith("data:"));
  check("9. only local requests", foreign.length === 0, q(foreign.slice(0, 3)));
  // The deliberate refusals (401 signed out, 403 for others, 409 stale) and the top bar's own Dossier index read, which
  // answers 503 because this server has no prepared Dossiers; anything else is a page error.
  const pageErrors = errors.filter((e) => !/status of 40[139]/.test(e.text)
    && !(e.url.endsWith("/api/dossiers") && /status of 503/.test(e.text)));
  check("9. no page error", pageErrors.length === 0, q(pageErrors.slice(0, 3)));
  close();
} catch (error) {
  check(`the check ran to its end: ${error.message}`, false);
} finally {
  for (const child of children) child.kill();
  await sleep(500);
  try { rmSync(root, { recursive: true, force: true }); } catch { /* Chrome may hold its profile briefly */ }
}
const failed = results.filter((ok) => !ok).length;
console.log(`\n${results.length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
