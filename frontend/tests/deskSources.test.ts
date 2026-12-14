// The sources fold's summary (spec 6): each feed family's last retrieval and the families needing attention, on the captured fixture
// and SYNTHETIC rows.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { DeskView, Family, Member, SourceLine } from "../src/desk.ts";
import { attentionLine, attentionNames, familyRetrievals, headerRetrieval, refreshStamp, retrievalWords }
  from "../src/deskSources.ts";

const news: DeskView = JSON.parse(readFileSync(new URL("./fixtures/desk-news.json", import.meta.url), "utf8"));
const source = (key: string, requested_at: string | null): SourceLine => ({ key, label: `Synthetic ${key}`,
  state: requested_at === null ? "never_refreshed" : "ok", requested_at, new: null, changed: null, reason: null });

const family = (id: string, members: Member[], state = "current"): Family => ({
  ...news.status.families.find((one) => one.id === id) as Family, state, members });
const member = (id: string, held: boolean, requested_at: string | null): Member => ({
  ...(news.status.families[0].members[0]), id, held, requested_at });
const line = (key: string, state: SourceLine["state"], requested_at: string | null): SourceLine => ({
  ...source(key, requested_at), state });
const official = (members: Member[], state = "current") => family("official-feeds", members, state);
const publisher = (members: Member[], state = "current") => family("publisher-feeds", members, state);

test("a family's time is its newest successful retrieval; a later failed request does not move it", () => {
  const families = [official([member("fed", true, "2026-11-16T20:17:04+00:00"),
    member("eia", true, "2026-11-16T20:17:13+00:00")])];
  const sources = [line("fed", "ok", "2026-11-16T20:17:04+00:00"), line("eia", "failed", "2026-12-03T18:48:00+00:00")];
  const [r] = familyRetrievals(families, sources);
  assert.equal(r.retrieved_at, "2026-11-16T20:17:13+00:00");
  assert.equal(retrievalWords(r), "official feeds retrieved 16 Nov, 20:17 UTC, 1 failed at their last attempt");
});

test("a partial success names its failed and skipped feeds", () => {
  const families = [official([member("a", true, "2026-12-03T18:48:00+00:00"), member("b", true, null),
    member("c", false, null), member("d", false, null)])];
  const sources = [line("a", "ok", "2026-12-03T18:48:00+00:00"), line("b", "failed", null),
    line("c", "not_requested", null), line("d", "not_requested", null)];
  const [r] = familyRetrievals(families, sources);
  assert.equal(retrievalWords(r), "official feeds retrieved 3 Dec, 18:48 UTC, 1 failed and 2 not requested at their last attempt");
  const three = { ...r, unreadable: 1 };
  assert.equal(retrievalWords(three), "official feeds retrieved 3 Dec, 18:48 UTC, 1 failed, 2 not requested and 1 with an "
    + "unreadable record at their last attempt");
});

test("a family never retrieved says so", () => {
  const families = [publisher([member("a", false, null), member("b", false, null), member("c", false, null)],
    "nothing_retrieved")];
  const sources = [line("a", "not_requested", null), line("b", "not_requested", null), line("c", "never_refreshed", null)];
  const [r] = familyRetrievals(families, sources);
  assert.equal(r.retrieved_at, null);
  assert.equal(retrievalWords(r), "publisher feeds never retrieved, 2 not requested at their last attempt, 1 never requested");
});

test("a family not read here, or unreadable, says so", () => {
  const [p] = familyRetrievals([publisher([], "not_enabled")], []);
  assert.equal(retrievalWords(p), "publisher feeds not read on this server");
  const [o] = familyRetrievals([official([], "cannot_read")], []);
  assert.equal(retrievalWords(o), "official feeds cannot be read");
  assert.equal(headerRetrieval([p, o]), null);
});

test("the header names each family with a retrieval", () => {
  const families = [official([member("a", true, "2026-11-16T20:17:00+00:00")]),
    publisher([member("b", true, "2026-10-28T00:59:00+00:00")])];
  const both = familyRetrievals(families, []);
  assert.equal(headerRetrieval(both), "Last retrieved: official feeds 16 Nov, 20:17 UTC · publisher feeds 28 Oct, 00:59 UTC");
  assert.equal(headerRetrieval([both[0]]), "Last retrieved: official feeds 16 Nov, 20:17 UTC");
  assert.equal(headerRetrieval([]), null);
  assert.equal(headerRetrieval([{ ...both[1], retrieved_at: null }]), null);
});

test("on the captured fixture each family's time is its newest held member's", () => {
  const got = familyRetrievals(news.status.families, news.news.sources);
  assert.deepEqual(got.map((r) => r.id), ["official-feeds", "publisher-feeds"]);
  for (const r of got) {
    const members = (news.status.families.find((one) => one.id === r.id) as Family).members;
    const times = members.filter((m) => m.held && m.requested_at !== null).map((m) => Date.parse(m.requested_at as string));
    assert.equal(Date.parse(r.retrieved_at as string), Math.max(...times));
  }
  assert.equal(headerRetrieval(got), "Last retrieved: official feeds 11 Nov, 15:00 UTC · publisher feeds 6 Nov, 15:00 UTC");
});

test("a refresh stamp is day, month and the UTC time", () => {
  assert.equal(refreshStamp("2026-11-16T20:17:00+00:00"), "16 Nov, 20:17 UTC");
  assert.equal(refreshStamp("2026-11-16T22:07:00+02:00"), "16 Nov, 20:07 UTC");
});

test("the families needing attention are named without their source in brackets", () => {
  const names = attentionNames(news.status.families);
  assert.deepEqual(names, ["publisher feeds", "treasury yields"]);
  assert.equal(attentionLine(names), "2 need attention: publisher feeds, treasury yields");
  assert.equal(attentionLine(["fuel prices"]), "1 needs attention: fuel prices");
  assert.equal(attentionLine([]), null);
  const family = news.status.families[0];
  const states = ["cannot_verify", "partial_coverage", "nothing_retrieved", "refresh_due", "current", "newer_held",
    "not_enabled", "newer_expected"];
  const named = attentionNames(states.map((state) => ({ ...family, state, title: `Family ${state} (EIA)` })));
  assert.deepEqual(named, ["family cannot_verify", "family partial_coverage", "family nothing_retrieved",
    "family refresh_due"]);
});
