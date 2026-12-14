// Local-only check of the administrator's Israel overview. All inputs are synthetic except the printed CBS schedule.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { freePort, sleep, startChrome } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const root = mkdtempSync(join(tmpdir(), "second-order-israel-"));
const shots = mkdtempSync(join(tmpdir(), "israel-review-"));
const children = [];
const origins = new Set();

async function start(world) {
  const port = await freePort();
  const origin = "http://127.0.0.1:" + port;
  const served = join(root, world);
  mkdirSync(served);
  const server = spawn(process.env.SECOND_ORDER_PYTHON ?? "python", [
    "tests/review_browser_server.py", "--port", String(port), "--root", served, "--israel", world,
  ], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  origins.add(origin);
  for (let i = 0; i < 300 && server.exitCode === null; i++) {
    const reply = await fetch(origin + "/api/israel").catch(() => null);
    if (reply) {
      assert.equal(reply.status, 200);
      const body = await reply.json();
      assert.ok(body.synthetic && body.provider_called === false);
      return origin;
    }
    await sleep(150);
  }
  throw new Error("Failed to start the " + world + " review server");
}

try {
  const { send, evaluate, waitFor, requests, errors, close } = await startChrome({ profile: join(root, "chrome"), children });
  for (const domain of ["Page", "Runtime", "Network", "Log"]) await send(domain + ".enable");
  for (const world of ["full", "no-boi", "never", "faults"]) {
    const origin = await start(world);
    for (const width of [1280, 390, 375]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 600 });
      await send("Page.navigate", { url: origin + "/israel" });
      assert.ok(await waitFor('!!document.querySelector(".il-page .il-synthetic")'));
      await evaluate("document.fonts.ready.then(() => true)");
      const info = await evaluate(`(() => {
        const all = (s) => [...document.querySelectorAll(s)];
        const nav = all("nav.site-nav a.site-link");
        return {
          text: document.querySelector(".il-page").innerText,
          nav: nav.map((e) => e.textContent.trim()),
          navRows: new Set(nav.map((e) => e.offsetTop)).size,
          fit: nav.every((e) => e.clientWidth > 0 && e.scrollWidth <= e.clientWidth + 1
            && e.getBoundingClientRect().right <= innerWidth + 1),
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          states: all(".il-tile").map((t) => t.dataset.state),
          scopes: all(".il-tile .il-scope").map((t) => t.textContent),
          rows: all(".il-decomp tr").length,
          permission: document.querySelector(".il-permission")?.textContent,
          links: all(".il-figure a").map((a) => decodeURIComponent(a.pathname)),
        };
      })()`);
      assert.equal(info.overflow, 0);
      assert.ok(info.fit && info.nav.includes("Israel") && info.nav.includes("Data"));
      assert.equal(info.navRows, 1, "Keep all six administrator sections on one row at " + width);
      assert.equal(info.states.length, 5);
      assert.match(info.text, /15 Dec 2026, 18:30 .*a plan, not a publication time/);
      assert.deepEqual(info.links.sort(), ["110045", "120010", "140690"].map((code) => "/data/series/cbs:" + code));
      if (world === "full") {
        assert.deepEqual(info.scopes, ["Personal research use", "Personal research use"]);
        assert.match(info.permission, /Consent has not been sought or given/);
        assert.match(info.text, /the month's average dollar price × the month's average rate/);
        assert.match(info.text, /ratio of the two lines, not the gap/);
        assert.equal(info.rows, 4);
        await evaluate("scrollTo(0, 0)");
        const shot = await send("Page.captureScreenshot", { format: "png" });
        writeFileSync(join(shots, width + ".png"), Buffer.from(shot.data, "base64"));
        const point = await evaluate(`(() => {
          const svg = document.querySelector(".il-chart svg");
          svg.scrollIntoView({block:"center", behavior:"instant"});
          const box = svg.getBoundingClientRect();
          return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
        })()`);
        await send("Input.dispatchMouseEvent", { type: "mouseMoved", ...point });
        assert.ok(await waitFor('!!document.querySelector(".il-tip")', 3000));
      } else if (world === "faults") {
        assert.ok(info.states.includes("failed") && info.states.includes("unreadable"));
      } else {
        assert.equal(info.permission, undefined);
        assert.equal(info.scopes.length, 0);
        assert.equal(info.rows, 0);
        if (world === "no-boi") assert.match(info.text, /Not connected on this server/);
        else assert.ok(info.states.every((state) => state === "never_refreshed"));
      }
      console.log("PASS", world, width);
    }
  }
  assert.deepEqual(requests.filter((r) => r.method !== "GET" || (!origins.has(new URL(r.url).origin)
    && !/^(data:|about:)/.test(r.url))), []);
  assert.deepEqual(errors.filter((e) => !e.url.endsWith("/favicon.ico")), []);
  console.log("Local GETs only. Screenshots in", shots);
  close();
} finally {
  for (const child of children) child.kill();
  await sleep(350);
  rmSync(root, { recursive: true, force: true, maxRetries: 3 });
}
