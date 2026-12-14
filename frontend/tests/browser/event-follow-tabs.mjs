// Headless Chrome for the event follow-up browser check (event-follow-check.mjs), one DevTools socket per tab. Every
// tab records into the lists it is given: each request ({tab, id, method, url, headers, body}), each reply's status by
// request id, each page error and error log entry, and each dialog, which it accepts. Not a check.
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { chromePath, sleep } from "./metals-kit.mjs";

const q = JSON.stringify;

/** `seen`: {requests, statuses, errors, dialogs}, the lists every tab adds to; `children`: where the browser's process
 * is kept for the check to end it; `metrics`: each tab's device metrics as it opens. Returns {startBrowser, newTab}. */
export function chromeTabs(seen, children, metrics) {
  const { requests, statuses, errors, dialogs } = seen;
  let devtools = null;
  async function connect(socketUrl, name, targetId = null) {
    const ws = new WebSocket(socketUrl);
    await new Promise((done, fail) => { ws.addEventListener("open", done, { once: true });
      ws.addEventListener("error", () => fail(new Error(`tab ${name} did not connect`)), { once: true }); });
    let counter = 0;
    const pending = new Map();
    const paused = [];
    const send = (method, params = {}) => new Promise((done, fail) => {
      const id = ++counter;
      const timer = setTimeout(() => { pending.delete(id); fail(new Error(`${method} did not answer in 120 s`)); }, 120000);
      pending.set(id, (message) => { clearTimeout(timer); if (message.error) fail(new Error(message.error.message));
        else done(message.result); });
      ws.send(JSON.stringify({ id, method, params }));
    });
    ws.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id && pending.has(message.id)) {
        pending.get(message.id)(message);
        pending.delete(message.id);
        return;
      }
      const p = message.params;
      if (message.method === "Network.requestWillBeSent") {
        requests.push({ tab: name, id: `${name}:${p.requestId}`, method: p.request.method, url: p.request.url,
          headers: p.request.headers ?? {}, body: p.request.postData ?? null });
      } else if (message.method === "Network.responseReceived") statuses.set(`${name}:${p.requestId}`, p.response.status);
      else if (message.method === "Runtime.exceptionThrown") {
        errors.push({ tab: name, text: p.exceptionDetails.exception?.description ?? p.exceptionDetails.text,
          url: p.exceptionDetails.url ?? "" });
      } else if (message.method === "Runtime.consoleAPICalled" && p.type === "error") {
        errors.push({ tab: name, text: p.args.map((arg) => arg.value ?? arg.description ?? "").join(" "), url: "" });
      } else if (message.method === "Log.entryAdded" && p.entry.level === "error") {
        errors.push({ tab: name, text: p.entry.text, url: p.entry.url ?? "" });
      } else if (message.method === "Page.javascriptDialogOpening") {
        dialogs.push({ tab: name, type: p.type });
        void send("Page.handleJavaScriptDialog", { accept: true });
      } else if (message.method === "Fetch.requestPaused") paused.push(p);
    });
    const evaluate = async (expression) =>
      (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
    const waitFor = async (expression, timeout = 30000) => {
      for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) {
        if (await evaluate(expression)) return true;
      }
      return false;
    };
    for (const domain of ["Page", "Runtime", "Network", "Log"]) await send(`${domain}.enable`);
    await send("Emulation.setFocusEmulationEnabled", { enabled: true });  // A tab behind the other still takes focus.
    await send("Emulation.setDeviceMetricsOverride", metrics);
    const tab = {
      name, send, evaluate, waitFor,
      front: () => send("Page.bringToFront"),
      width: (wanted) => send("Emulation.setDeviceMetricsOverride", wanted),
      type: async (text) => { await send("Input.insertText", { text }); await sleep(120); },
      click: (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)});
        if (!e || e.disabled) return false; e.click(); return true; })()`),
      focus: (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
        e.focus(); return true; })()`),
      has: (selector) => evaluate(`!!document.querySelector(${q(selector)})`),
      text: (selector) => evaluate(`document.querySelector(${q(selector)})?.textContent.replace(/\\s+/g, " ").trim() ?? null`),
      go: async (server, path, ready) => {
        await send("Page.navigate", { url: `${server.base}${path}` });
        const ok = await waitFor(ready);
        await sleep(250);
        return ok;
      },
      /** The next request held by Fetch whose path is `path`, waiting up to 15 s. */
      nextPaused: async (path) => {
        for (const start = Date.now(); Date.now() - start < 15000; await sleep(50)) {
          const at = paused.findIndex((one) => new URL(one.request.url).pathname === path);
          if (at >= 0) return paused.splice(at, 1)[0];
        }
        return null;
      },
      fits: () => evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
      /** The shown targets matched by `selector` less than 44 px high. */
      small: (selector) => evaluate(`[...document.querySelectorAll(${q(selector)})]
        .filter((e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden")
        .map((e) => ({ what: e.tagName.toLowerCase() + " " + (e.textContent.trim().slice(0, 24) || e.dataset.field || ""),
          h: Math.round(e.getBoundingClientRect().height * 10) / 10 })).filter((one) => one.h < 43.5)`),
      close: async () => { ws.close(); if (targetId) await fetch(`http://127.0.0.1:${devtools}/json/close/${targetId}`); },
    };
    return tab;
  }
  async function startBrowser(profile) {
    children.push(spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
      "--no-first-run", "--disable-gpu", "--hide-scrollbars", "about:blank"], { stdio: "ignore" }));
    let socketUrl;
    for (let i = 0; i < 150 && !socketUrl; i++) {
      try {
        devtools = readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
        socketUrl = (await (await fetch(`http://127.0.0.1:${devtools}/json/list`)).json())
          .find((target) => target.type === "page")?.webSocketDebuggerUrl;
      } catch { /* starting */ }
      if (!socketUrl) await sleep(200);
    }
    if (!socketUrl) throw new Error("Chrome's DevTools endpoint did not start.");
    return connect(socketUrl, "A");
  }
  async function newTab(name) {
    const opened = await (await fetch(`http://127.0.0.1:${devtools}/json/new?about:blank`, { method: "PUT" })).json();
    return connect(opened.webSocketDebuggerUrl, name, opened.id);
  }
  return { startBrowser, newTab };
}
