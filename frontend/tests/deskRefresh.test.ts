// The one Refresh client (desk-refresh-0.1): fail-closed reader, per-source summary with the finish time, one request
// naming the account the page was opened for, and never a retry. Replies and the account are SYNTHETIC.
import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import type { SourceLine } from "../src/desk.ts";
import { deskRefreshRefusal, refreshDesk, refreshSummary, type DeskRefresh } from "../src/deskRefresh.ts";

const row = (source: string, outcome: string, extra: Record<string, unknown> = {}) => ({ source, outcome,
  detail: null, acquisition: null, ...extra });
const counts = { new: 2, changed: 1, unchanged: 7, no_longer_listed: 0, skipped: 0, duplicates: 0, not_retained: 0,
  basis: null };
const reply = (): DeskRefresh => ({ refresh_version: "desk-refresh-0.1",
  inbox: [row("fed-monetary", "ok", { acquisition: { counts, http_status: 200 } }), row("bls-cpi", "not_requested")],
  publishers: [row("pub-a", "ok"), row("pub-b", "failed", { acquisition: { counts: null, http_status: 503 } })],
  publishers_note: null, finished_at: "2026-11-17T09:42:13.512000+00:00" } as DeskRefresh);
const AT = "Refresh finished 17 Nov, 09:42 UTC. ";
const sources = (): SourceLine[] => ["fed-monetary", "bls-cpi", "pub-a", "pub-b"].map((key) => ({ key,
  label: `Synthetic ${key}`, state: "ok", requested_at: null, new: null, changed: null, reason: null }));
const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; bindAdminAccount(null); });
const answer = (status: number, body: unknown) => async () => new Response(JSON.stringify(body), { status });

test("the refresh reply is read fail-closed and summarised per source", () => {
  assert.equal(deskRefreshRefusal(reply()), null);
  assert.ok(deskRefreshRefusal({ ...reply(), refresh_version: "x" })?.startsWith("refresh_version: "));
  assert.ok(deskRefreshRefusal({ ...reply(), inbox: "no" })?.startsWith("inbox: "));
  assert.ok(deskRefreshRefusal({ ...reply(), publishers: [{ source: 1 }] }) !== null);
  assert.ok(deskRefreshRefusal({ ...reply(), publishers_note: 5 }) !== null);
  const { finished_at: _, ...untimed } = reply();
  for (const finished of [undefined, null, "", "yesterday", "2026-11-17T09:42:13", "2026-11-17", "2026-13-40T09:42:13Z"]) {
    assert.equal(deskRefreshRefusal(finished === undefined ? untimed : { ...reply(), finished_at: finished }),
      "finished_at: is not a time with its offset", String(finished));
  }
  assert.equal(deskRefreshRefusal({ ...reply(), finished_at: "2026-11-17T11:42:13+02:00" }), null);
  const s = refreshSummary(reply(), sources());
  assert.equal(s.text, `${AT}Feeds requested: 2 updated, 1 not requested, 1 did not refresh.`);
  assert.equal(s.tone, "error");
  assert.equal(s.lines[0], "Synthetic fed-monetary: 2 new, 7 unchanged, 1 changed.");
  assert.equal(s.lines[1], "Synthetic bls-cpi: not requested.");
  assert.equal(s.lines[3], "Synthetic pub-b: did not refresh (HTTP 503); its earlier entries are kept.");
  const quiet = refreshSummary({ ...reply(), inbox: [row("a", "ok")], publishers: null,
    publishers_note: "The publisher feeds are refreshed on a server with accounts." }, []);
  assert.equal(quiet.text, `${AT}Each feed was requested once: 1 updated. The publisher feeds are refreshed on a server `
    + "with accounts.");
  // The time is read in UTC, whatever offset the server stated it with.
  assert.ok(refreshSummary({ ...reply(), finished_at: "2026-11-18T01:05:00+02:00" }, []).text
    .startsWith("Refresh finished 17 Nov, 23:05 UTC. "));
  assert.equal(quiet.tone, "done");
});

test("the summary says each feed was requested once only when every feed was", () => {
  const of = (...outcomes: string[]) => refreshSummary({ ...reply(), publishers: null,
    inbox: outcomes.map((outcome, n) => row(`s${n}`, outcome)) }, []).text;
  assert.equal(of("ok", "ok", "failed"), `${AT}Each feed was requested once: 2 updated, 1 did not refresh.`);
  assert.equal(of("ok", "not_requested", "not_requested"), `${AT}Feeds requested: 1 updated, 2 not requested.`);
  assert.equal(of("failed", "not_requested"), `${AT}Feeds requested: 0 updated, 1 not requested, 1 did not refresh.`);
  // A feed skipped for its unreadable record was not requested either.
  assert.equal(of("ok", "skipped_unreadable"), `${AT}Feeds requested: 1 updated, 1 did not refresh.`);
  assert.equal(of("not_requested", "skipped_unreadable"), `${AT}No feed was requested.`);
  assert.equal(of(), `${AT}No feed was requested.`);
});

test("a good reply is done and the request is the one POST with its header", async () => {
  const calls: { url: string; init: RequestInit }[] = [];
  globalThis.fetch = (async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    return new Response(JSON.stringify(reply()), { status: 200 });
  }) as typeof fetch;
  const result = await refreshDesk();
  assert.equal(result.state, "done");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/api/desk/refresh");
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].init.body, "{}");
  assert.equal((calls[0].init.headers as Record<string, string>)["X-Second-Order-Desk-Refresh"], "1");
  // Local operator (no account bound): no binding is sent.
  assert.equal("X-Second-Order-Account" in (calls[0].init.headers as Record<string, string>), false);
});

test("the request names the administrator the page was opened for, and keeps naming them", async () => {
  const sent: Record<string, string>[] = [];
  globalThis.fetch = (async (_url: string, init: RequestInit) => {
    sent.push(init.headers as Record<string, string>);
    return new Response(JSON.stringify(reply()), { status: 200 });
  }) as typeof fetch;
  bindAdminAccount("synthetic-admin-a");
  await refreshDesk();
  await refreshDesk();  // Whatever the browser's cookie says now, the page still names the account it was opened for.
  assert.deepEqual(sent.map((headers) => headers["X-Second-Order-Account"]), ["synthetic-admin-a", "synthetic-admin-a"]);
});

test("a page opened for another account is refused with the server's words and nothing is retried", async () => {
  let calls = 0;
  const detail = "This page was opened for another account than the one now signed in on this browser. Nothing was "
    + "read or changed. Reload the page to continue as the account now signed in.";
  globalThis.fetch = (async () => {
    calls += 1;
    return new Response(JSON.stringify({ contract: "user-api-0.5", code: "account_changed", detail }), { status: 401 });
  }) as typeof fetch;
  bindAdminAccount("synthetic-admin-a");
  assert.deepEqual(await refreshDesk(), { state: "failed", message: detail, accountChanged: true });
  assert.equal(calls, 1);
  // Another 401 (a session that ended) is a plain refusal, not a changed account.
  globalThis.fetch = answer(401, { contract: "user-api-0.5", code: "session_expired", detail: "Sign in again." }) as typeof fetch;
  assert.deepEqual(await refreshDesk(), { state: "failed", message: "Sign in again." });
});

test("a lost reply is unconfirmed and nothing is sent again", async () => {
  let calls = 0;
  globalThis.fetch = (async () => { calls += 1; throw new TypeError("network"); }) as typeof fetch;
  const result = await refreshDesk();
  assert.equal(result.state, "unconfirmed");
  assert.equal(calls, 1);
});

test("refusals: 4xx failed, 5xx unconfirmed, with the server's detail; an unreadable reply is unconfirmed", async () => {
  globalThis.fetch = answer(409, { detail: "A refresh is already running.", code: "refresh_in_progress" }) as typeof fetch;
  assert.deepEqual(await refreshDesk(), { state: "failed", message: "A refresh is already running." });
  globalThis.fetch = answer(500, { detail: "Server fault." }) as typeof fetch;
  assert.deepEqual(await refreshDesk(), { state: "unconfirmed", message: "Server fault." });
  globalThis.fetch = answer(200, { refresh_version: "desk-refresh-0.1" }) as typeof fetch;
  assert.equal((await refreshDesk()).state, "unconfirmed");
});
