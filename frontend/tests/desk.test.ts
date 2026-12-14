// The Desk, against replies the backend serves (captured by tests/test_desk_api.py into fixtures/desk-*.json and
// fixtures/follow-up-after-*.json): an empty desk, a desk with events, follow-ups and status, one without the feed
// contact and one whose follow-ups ledger is inconsistent. The reader is fail-closed and names the place and rule of
// each refusal. A closing is one POST; a lost reply is settled from the record that follows its parent and is never
// sent again. Every owner text here is a marked test value, never a view of the owner's.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { atEnds } from "./serverTextCases.ts";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import {
  archiveLine, closedLines, closeFollowUp, contactLine, contactNowLine, coverageLine, DESK_VIEW_VERSION, deskRefusal,
  dueLabel, dueOf, eventPath, fetchDesk, FOLLOW_UP_HEADER, laterBasisLine, memberArchiveLine, memberDates, memberLabel,
  memberNote, notHeldLine, settleFollowUp, waitingRows, type ClosingBody, type DeskView, type Family, type Sent,
} from "../src/desk.ts";

type Name = "empty" | "ready" | "partial" | "ledger-invalid" | "news" | "news-unreadable" | "home";
const NAMES: readonly Name[] = ["empty", "ready", "partial", "ledger-invalid", "news", "news-unreadable", "home"];
const fixture = (name: Name): DeskView =>
  JSON.parse(readFileSync(new URL(`./fixtures/desk-${name}.json`, import.meta.url), "utf8"));
const after = (name: "closing" | "none") =>
  JSON.parse(readFileSync(new URL(`./fixtures/follow-up-after-${name}.json`, import.meta.url), "utf8"));
const loose = (value: unknown) => value as Record<string, unknown>;
const family = (view: DeskView, id: string): Family => view.status.families.find((item) => item.id === id)!;

function refusalOf(name: Name, change: (view: DeskView) => void): string | null {
  const view = fixture(name);
  change(view);
  return deskRefusal(view);
}
/** The reply is refused at `place`, and the refusal names the place and rule, never a served value. */
function refusedAt(place: string, name: Name, change: (view: DeskView) => void): void {
  const refusal = refusalOf(name, change);
  assert.ok(refusal?.startsWith(`${place}: `), `expected a refusal at ${place}, got ${refusal}`);
  assert.doesNotMatch(refusal, /Synthetic|TEST VALUE|operator|eia\.gov/, "a refusal names a place, never a value");
}

// ---------------------------------------------------------------- the reader

test("the reader accepts each captured reply and refuses a changed version or an unknown field", () => {
  for (const name of NAMES) assert.equal(deskRefusal(fixture(name)), null, name);
  assert.equal(fixture("ready").view_version, DESK_VIEW_VERSION);
  refusedAt("view_version", "ready", (view) => { loose(view).view_version = "desk-view-0.2"; });
  refusedAt("provider_called", "ready", (view) => { loose(view).provider_called = true; });
  refusedAt("reply", "ready", (view) => { loose(view).extra = 1; });
  refusedAt("reply", "ready", (view) => { delete loose(view).status; });
  assert.equal(deskRefusal(null), "reply: does not have exactly the expected fields");
  refusedAt("news", "ready", (view) => { delete loose(view.news).first_view; });
  refusedAt("news.items[0]", "news", (view) => { loose(view.news.items[0]).score = 1; });
  refusedAt("news.sources[1]", "partial", (view) => { loose(view.news.sources[1]).total = 2; });
  refusedAt("follow_ups.threads.items[1]", "ready", (view) => {
    loose(view.follow_ups.threads.items[1]).outcome = "met";
  });
  refusedAt("follow_ups.closed.items[0]", "ready", (view) => {
    delete loose(view.follow_ups.closed.items[0]).reopened;
  });
  refusedAt("follow_ups.chains.items[0]", "ready", (view) => { loose(view.follow_ups.chains.items[0]).score = 1; });
  refusedAt("follow_ups", "ready", (view) => { delete loose(view.follow_ups).rounds; });
  refusedAt("follow_ups.rounds.items[0]", "ready", (view) => {
    loose(view.follow_ups).rounds = { state: "ready", problem: null, items: [{ id: "eia-weekly:WDISTUS1:2026-10-30" }] };
  });
  refusedAt("status.families[0]", "ready", (view) => { loose(view.status.families[0]).score = 1; });
  refusedAt("status.families[3].members[0]", "ready", (view) => {
    loose(view.status.families[3].members[0]).latest = true;
  });
  refusedAt("contact", "ready", (view) => { loose(view.contact).value = "x"; });
  // A feed's last attempt is a time, its archive a state with a problem only when unreadable, and the family lists
  // exactly the members whose archive cannot be read.
  refusedAt("status.families[0].members[0].attempted_at", "ready", (view) => {
    loose(family(view, "official-feeds").members[0]).attempted_at = "yesterday";
  });
  refusedAt("status.families[0].members[0].archive", "ready", (view) => {
    family(view, "official-feeds").members[0].archive = { state: "unreadable", problem: null };
  });
  refusedAt("status.families[0].members[0].archive", "ready", (view) => {
    family(view, "official-feeds").members[0].archive = { state: "ok", problem: "x" };
  });
  refusedAt("status.families[0].archive_problems", "ready", (view) => {
    family(view, "official-feeds").archive_problems = [{ id: "fed-monetary", title: "x", problem: "y" }];
  });
  refusedAt("status.families[1].archive_problems", "ready", (view) => {
    family(view, "publisher-feeds").archive_problems = [{ id: "x", title: "x", problem: "y" }];
  });
  // An entry's link goes only to its own publisher's host, and a page path is a path of this site.
  refusedAt("news.older[0].link", "ready", (view) => { view.news.older[0].link = "https://example.org/x"; });
  refusedAt("follow_ups.threads.items[0].path", "ready", (view) => {
    view.follow_ups.threads.items[0].path = "https://example.org/";
  });
  refusedAt("status.families[2].action", "ready", (view) => { family(view, "treasury-yields").action.target = "//x"; });
  // An inconsistent ledger lists no thread and no closing.
  refusedAt("follow_ups.threads", "ledger-invalid", (view) => {
    view.follow_ups.threads = fixture("ready").follow_ups.threads;
  });
});

test("a withheld family and a placeholder member are read like any other", () => {
  // A read that fails becomes a member that is not held (an id such as "chains"); a family that fails is withheld.
  const view = fixture("ready");
  const analyses = family(view, "analyses");
  const placeholder = { ...analyses.members[0], id: "chains", title: "Event chains", file: "not_applicable",
    held: false, not_held_reason: "unreadable", requested_at: null, data_through: null, published: null,
    newer_held: null, note: null, path: null, data_days: null, state: "cannot_verify",
    sentence: "Cannot be verified: the retained file does not match its record." };
  analyses.members.splice(2, 1, placeholder);
  analyses.state = "partial_coverage";
  analyses.coverage = { members: 4, held: 3, not_held: [{ id: "chains", title: "Event chains",
    reason: "the record cannot be read" }] };
  Object.assign(family(view, "fuel-prices"), { state: "cannot_read", coverage: null, held_state: null,
    members: [], problem: "OSError" });
  assert.equal(deskRefusal(view), null);
  assert.equal(coverageLine(analyses), "3 of 4 retrieved · 1 not held: the record cannot be read");
  assert.equal(coverageLine(family(view, "fuel-prices")), null);
  // A withheld family says why, and holds nothing.
  refusedAt("status.families[3]", "ready", (one) => {
    Object.assign(family(one, "fuel-prices"), { state: "cannot_read", coverage: null, held_state: null,
      problem: null, members: [] });
  });
  refusedAt("status.families[3]", "ready", (one) => {
    Object.assign(family(one, "fuel-prices"), { state: "cannot_read", coverage: null, held_state: null,
      problem: "OSError" });
  });
});

test("a family with members not held never reads current", () => {
  refusedAt("status.families[0].state", "partial", (view) => { family(view, "official-feeds").state = "current"; });
  refusedAt("status.families[0].state", "empty", (view) => {
    family(view, "official-feeds").state = "partial_coverage";
  });
  refusedAt("status.families[0].coverage", "partial", (view) => {
    family(view, "official-feeds").coverage!.held = 5;
  });
  refusedAt("status.families[0].coverage", "partial", (view) => {
    family(view, "official-feeds").coverage!.not_held.pop();
  });
  // The held members' state is the most severe among them.
  refusedAt("status.families[4].held_state", "ready", (view) => {
    family(view, "sector-data").held_state = { state: "current", member: "synthetic-usgs-csv-2026" };
  });
  refusedAt("status.families", "ready", (view) => { view.status.families.reverse(); });
});

test("fetches the Desk with one GET and reads it fail-closed", async () => {
  const seen: Call[] = [];
  const loaded = await withFetch(replying(200, fixture("ready"), seen), () => fetchDesk());
  assert.equal(loaded.state, "ready");
  assert.deepEqual(seen.map((call) => [call.url, call.init.method]), [["/api/desk", undefined]]);
  const changed = fixture("ready");
  loose(changed).view_version = "desk-view-0.2";
  assert.deepEqual(await withFetch(replying(200, changed), () => fetchDesk()), { state: "error",
    message: "The reply could not be read by this page (view_version: is not the version this page reads)." });
  assert.deepEqual(await withFetch(replying(403, { detail: "Administrators only" }), () => fetchDesk()),
    { state: "error", message: "Administrators only" });
  const down = await withFetch((async () => { throw new TypeError("refused"); }) as typeof fetch, () => fetchDesk());
  assert.equal(down.state, "error");
});

test("an entry id with a colon is encoded once in its address", () => {
  assert.equal(eventPath("fed-monetary:0123456789abcdef0123"), "/events/inbox/fed-monetary%3A0123456789abcdef0123");
  // The server's paths are built the same way.
  const view = fixture("ready");
  assert.equal(view.follow_ups.threads.items[0].path, eventPath(view.follow_ups.threads.items[0].about.id));
});

test("a contact every refresh would refuse reads set but not usable, with its reason and never its value", () => {
  const ready = fixture("ready");
  ready.contact = { state: "set", origin: "windows_user", problem: null };
  assert.equal(deskRefusal(ready), null);
  assert.equal(contactLine(ready.contact), "Feed contact: set, found in the Windows user's environment.");
  assert.equal(contactLine(fixture("partial").contact),
    "Feed contact: not set. The feeds that require one are not requested.");
  const unusable = fixture("ready");
  unusable.contact = { state: "unusable", origin: "process", problem: "it runs over more than one line" };
  assert.equal(deskRefusal(unusable), null);
  // Every refresh refuses such a value before any feed is requested (api.py, news_feeds.fetcher_for).
  assert.equal(contactLine(unusable.contact), "Feed contact: set in the server's process environment, but not "
    + "usable: it runs over more than one line. Every feed refresh is refused until it is corrected, so no feed is "
    + "requested.");
  refusedAt("contact", "ready", (view) => { view.contact = { state: "unusable", origin: "process", problem: null }; });
  refusedAt("contact", "ready", (view) => { view.contact = { state: "set", origin: "process", problem: "x" }; });
  refusedAt("contact", "ready", (view) => { view.contact = { state: "unusable", origin: null, problem: "x" }; });
});

// ---------------------------------------------------------------- the status rows

test("a partial family leads with its coverage and its reason", () => {
  assert.equal(coverageLine(family(fixture("partial"), "official-feeds")),
    "3 of 5 retrieved · 2 not requested at the last attempt: the contact was not set then");
  // The row also names the feeds that are not held, each with its reason as served.
  assert.equal(notHeldLine(family(fixture("partial"), "official-feeds")), "Not held: BLS: The Employment Situation "
    + "(not requested at its last attempt: the contact was not set then); BLS: Consumer Price Index (not requested at "
    + "its last attempt: the contact was not set then).");
  assert.equal(notHeldLine(family(fixture("ready"), "official-feeds")), null);
  assert.equal(coverageLine(family(fixture("empty"), "official-feeds")), "0 of 5 retrieved · 5 never requested");
  const mixed = family(fixture("partial"), "official-feeds");
  mixed.coverage!.not_held[1].reason = "the last request failed and nothing earlier is held";
  mixed.members.find((member) => member.id === mixed.coverage!.not_held[1].id)!.not_held_reason =
    "last_request_failed";
  assert.equal(coverageLine(mixed), "3 of 5 retrieved · 1 not requested at the last attempt: the contact was not set "
    + "then · 1 not held: the last request failed and nothing earlier is held");
});

test("the coverage line is keyed on the members' reason codes, not on the server's wording", () => {
  const view = family(fixture("partial"), "official-feeds");
  for (const item of view.coverage!.not_held) item.reason = "worded differently by the server";
  assert.equal(coverageLine(view), "3 of 5 retrieved · 2 not requested at the last attempt: the contact was not set "
    + "then");
  const empty = family(fixture("empty"), "official-feeds");
  for (const item of empty.coverage!.not_held) item.reason = "worded differently by the server";
  assert.equal(coverageLine(empty), "0 of 5 retrieved · 5 never requested");
});

test("an attempt not sent for want of a contact is history, and the contact as it is now is said apart", () => {
  const partial = fixture("partial");
  const feeds = family(partial, "official-feeds");
  const cpi = feeds.members.find((member) => member.id === "bls-cpi")!;
  assert.equal(memberLabel(cpi), "Not requested: no contact at its last attempt");
  assert.equal(cpi.sentence, "Not requested at its last attempt, on 2026-11-11: the contact was not set then.");
  for (const text of [memberLabel(cpi), coverageLine(feeds), notHeldLine(feeds), cpi.sentence]) {
    assert.doesNotMatch(text ?? "", /contact is not set/, "the attempt is not worded as the contact now");
  }
  // The now-line appears only where a feed waits on the contact, and never holds the value (it is never served).
  assert.equal(contactNowLine(partial.contact, 0), null);
  assert.equal(contactNowLine(partial.contact, 2), "The feed contact is still not set: a refresh does not request "
    + "the feeds that need one.");
  assert.equal(contactNowLine({ state: "set", origin: "windows_user", problem: null }, 2), "The feed contact is set "
    + "now, found in the Windows user's environment: the next refresh requests the feeds that were not requested "
    + "then.");
  assert.equal(contactNowLine({ state: "unusable", origin: "process", problem: "it runs over more than one line" }, 1),
    "The feed contact is set now in the server's process environment, but not usable: it runs over more than one "
    + "line. Every feed refresh is refused until it is corrected.");
});

test("an archive that cannot be read is shown on its family row, apart from the state of its record", () => {
  const view = fixture("ready");
  const feeds = family(view, "official-feeds");
  const state = feeds.state;
  const eia = feeds.members.find((member) => member.id === "eia-todayinenergy")!;
  const problem = "The local archive is not readable JSON";
  eia.archive = { state: "unreadable", problem };
  assert.match(deskRefusal(view) ?? "", /^status\.families\[0\]\.archive_problems: /, "listed on its family too");
  feeds.archive_problems = [{ id: eia.id, title: eia.title, problem }];
  assert.equal(deskRefusal(view), null);
  assert.equal(feeds.state, state, "the record's state is unchanged");
  assert.equal(archiveLine(feeds), `Version history cannot be verified for ${eia.title} (${problem}). Its feed record `
    + "reads, and the state and dates shown come from it; its earlier versions and version numbers cannot be shown "
    + "while its archive cannot be read.");
  assert.equal(memberArchiveLine(eia), `Version history cannot be verified (${problem}). The feed record reads; `
    + "earlier versions and version numbers cannot be shown while the archive cannot be read.");
  const fed = feeds.members.find((member) => member.id === "fed-monetary")!;
  fed.archive = { state: "unreadable", problem: "The local archive holds a malformed entry" };
  feeds.archive_problems = [{ id: fed.id, title: fed.title, problem: fed.archive.problem! },
    { id: eia.id, title: eia.title, problem }];
  assert.equal(deskRefusal(view), null);
  assert.equal(archiveLine(feeds), `Version history cannot be verified for ${fed.title} (The local archive holds a `
    + `malformed entry); ${eia.title} (${problem}). Their feed records read, and the state and dates shown come from `
    + "them; their earlier versions and version numbers cannot be shown while their archives cannot be read.");
  // Nothing is said where every archive reads, or where a member has no archive.
  assert.equal(archiveLine(family(fixture("ready"), "official-feeds")), null);
  assert.equal(memberArchiveLine(family(fixture("ready"), "official-feeds").members[0]), null);
  assert.equal(memberArchiveLine(family(fixture("ready"), "fuel-prices").members[0]), null);
});

test("an archive problem says whether the feed record reads, cannot be read either, or is not held", () => {
  const feeds = family(fixture("ready"), "official-feeds");
  const [fed, eia] = ["fed-monetary", "eia-todayinenergy"].map((id) => feeds.members.find((m) => m.id === id)!);
  const problem = "The local archive is not readable JSON";
  const shown = (member: typeof fed) => ({ id: member.id, title: member.title, problem });
  const tail = "earlier versions and version numbers cannot be shown while";
  // The record cannot be read either (the member is not held for that reason).
  Object.assign(fed, { held: false, not_held_reason: "unreadable", state: "cannot_verify",
    archive: { state: "unreadable", problem } });
  feeds.archive_problems = [shown(fed)];
  assert.equal(archiveLine(feeds), `Version history cannot be verified for ${fed.title} (${problem}; its feed record `
    + `cannot be read either). Its ${tail} its archive cannot be read.`);
  assert.equal(memberArchiveLine(fed), `Version history cannot be verified (${problem}). The feed record cannot be `
    + `read either; ${tail} the archive cannot be read.`);
  // No record is held at all (an archive left ahead of a record never written).
  Object.assign(fed, { not_held_reason: "never_requested", state: "never_requested" });
  assert.equal(archiveLine(feeds), `Version history cannot be verified for ${fed.title} (${problem}; no feed record is `
    + `held). Its ${tail} its archive cannot be read.`);
  assert.equal(memberArchiveLine(fed), `Version history cannot be verified (${problem}). No feed record is held; `
    + `${tail} the archive cannot be read.`);
  // One record reads and one does not: neither is said to read for the other.
  Object.assign(fed, { not_held_reason: "unreadable", state: "cannot_verify" });
  eia.archive = { state: "unreadable", problem };
  feeds.archive_problems = [shown(fed), shown(eia)];
  assert.equal(archiveLine(feeds), `Version history cannot be verified for ${fed.title} (${problem}; its feed record `
    + `cannot be read either); ${eia.title} (${problem}). Where a feed record reads, the state and dates shown come `
    + `from it; ${tail} an archive cannot be read.`);
  // A record that reads although nothing is held (its last attempt failed, or went without the contact) still reads.
  Object.assign(fed, { not_held_reason: "last_request_failed", state: "never_requested" });
  assert.match(archiveLine(feeds) ?? "", /Their feed records read, and the state and dates shown come from them;/);
});

test("a member's dates carry no expected-next clause of the page's own", () => {
  const member = { ...family(fixture("ready"), "analyses").members[0], requested_at: null, requested_days: null,
    data_through: null, data_days: null, published: null, edition_date: null, period_end: null,
    expected_next: { date: "2026-12-01", basis: "the usual schedule", passed: false } };
  // The date and basis reach the owner through the server's state sentence, so the dates line never repeats them.
  assert.equal(memberDates(member), "");
  assert.equal(memberDates({ ...member, expected_next: { ...member.expected_next, passed: true } }), "");
  assert.equal(memberDates({ ...member, data_through: "2026-11-01", data_days: 10 }), "Data through 2026-11-01 (10 days ago)");
});

test("a feed's newest publication stated as a date only says so (Ruling 10); the home's WTO feed is one", () => {
  const member = { ...family(fixture("ready"), "analyses").members[0], requested_at: null, requested_days: null,
    published: null, edition_date: null, period_end: null, expected_next: null };
  assert.equal(memberDates({ ...member, data_through: "2026-11-13", data_basis: "date_only", data_days: 5 }),
    "Data through 13 Nov 2026 (date only), 5 days ago");
  assert.equal(memberDates({ ...member, data_through: "2026-11-13", data_basis: null, data_days: 5 }),
    "Data through 2026-11-13 (5 days ago)");
  const wto = family(fixture("home"), "official-feeds").members.find((one) => one.id === "wto-news");
  assert.deepEqual([wto?.data_through, wto?.data_basis], ["2026-11-13", "date_only"]);
  assert.match(memberDates(wto!), /^Requested 17 Nov 2026, 15:00 UTC \(1 day ago\) · Data through 13 Nov 2026 \(date only\), 5 days ago$/i);
  // A date only needs a date; a basis on a member with no date, or another word, is refused.
  const view = fixture("home");
  const feeds = family(view, "official-feeds");
  feeds.members = feeds.members.map((one) => one.id === "bls-cpi" ? { ...one, data_basis: "date_only" } : one);
  assert.match(deskRefusal(view) ?? "", /data_basis/);
  const other = fixture("home");
  family(other, "official-feeds").members[0].data_basis = "approximate" as never;
  assert.match(deskRefusal(other) ?? "", /data_basis/);
  assert.equal(deskRefusal(fixture("home")), null);
});

test("a member whose last request failed is tagged by that, never Never requested", () => {
  const notHeld = family(fixture("empty"), "official-feeds").members[0];
  assert.equal(notHeld.state, "never_requested");
  assert.equal(memberLabel(notHeld), "Never requested");  // Never requested, as its facts say.
  const failed = { ...notHeld, not_held_reason: "last_request_failed",
    sentence: "Not held: the last request failed and nothing earlier is held." };
  assert.equal(memberLabel(failed), "Not held: last request failed");
});

test("a held member whose request time is not recorded is tagged by that, never Never requested", () => {
  const held = family(fixture("ready"), "official-feeds").members[0];
  assert.equal(memberLabel(held), "Current");  // Every other member reads its state's fixed word.
  const unrecorded = { ...held, requested_at: null, requested_days: null, state: "never_requested",
    sentence: "Held, but the time it was requested is not recorded." };
  // The member's tag, and the family's held-state line, which shows the label of the member that gives it.
  assert.equal(memberLabel(unrecorded), "Request time not recorded");
});

test("a current analysis shows its note as served, with no label", () => {
  const analyses = family(fixture("ready"), "analyses");
  const current = analyses.members.filter((member) => member.state === "current");
  assert.ok(current.length > 0);
  for (const member of current) {
    assert.equal(memberNote(member), "No newer data is held for what it rests on.", member.id);
    assert.equal(laterBasisLine(member), null, member.id);
  }
  // A member that holds newer data says so in its own sentence; nothing is repeated apart.
  const thesis = analyses.members.find((member) => member.state === "newer_held")!;
  assert.equal(laterBasisLine(thesis), null);
});

test("a cannot-verify member names its cause on its line and on the family row, and its later basis apart", () => {
  const cause = "The passage a:1 is not found where it is cited";
  const later = "The thesis has a newer published version (2) than the one this chain was pinned on (1)";
  const view = fixture("ready");
  const analyses = family(view, "analyses");
  const chain = analyses.members.find((member) => member.id.startsWith("chain:"))!;
  // As the server serves it: the cause in the note and the sentence, the later basis in newer_held.
  Object.assign(chain, { file: "changed", state: "cannot_verify", note: cause, newer_held: later,
    sentence: `Cannot be verified: ${cause}.` });
  Object.assign(analyses, { state: "cannot_verify", held_state: { state: "cannot_verify", member: chain.id } });
  assert.equal(deskRefusal(view), null);
  // The family row shows the sentence of the member that gives its state: the cause, never the later basis.
  const worst = analyses.members.find((member) => member.id === analyses.held_state!.member)!;
  assert.equal(worst.sentence, `Cannot be verified: ${cause}.`);
  // On the member's own line the cause is stated once, by the sentence; the later basis is apart, with its own label.
  assert.equal(memberNote(chain), null);
  assert.equal(laterBasisLine(chain), `Newer data is also held: ${later}.`);
  // A cause the sentence does not state (a server that words it otherwise) is still shown, as served.
  assert.equal(memberNote({ ...chain, sentence: "Cannot be verified: the retained file does not match its record." }),
    cause);
});

test("a full family has no coverage line", () => {
  const view = fixture("ready");
  for (const id of ["official-feeds", "fuel-prices", "sector-data", "company-reports", "analyses"]) {
    assert.equal(coverageLine(family(view, id)), null, id);
  }
  // Nothing to cover, and a family the server withholds, have none either: their state says it.
  assert.equal(coverageLine(family(view, "treasury-yields")), null);
  assert.equal(coverageLine(family(view, "publisher-feeds")), null);
});

// ---------------------------------------------------------------- the follow-ups

test("due labels: overdue, due, later, undated", () => {
  assert.equal(dueLabel({ due: "overdue", check_by: "2026-11-10" }), "Overdue · 2026-11-10");
  assert.equal(dueLabel({ due: "due", check_by: "2026-11-18" }), "Due · 2026-11-18");
  assert.equal(dueLabel({ due: "later", check_by: "2026-11-20" }), "Later · 2026-11-20");
  assert.equal(dueLabel({ due: "undated", check_by: null }), "Undated");
  // The states follow follow_ups._due: before today, within 7 days, later, none.
  const today = "2026-11-11";
  assert.deepEqual(["2026-11-10", "2026-11-11", "2026-11-18", "2026-11-19", null].map((day) => dueOf(day, today)),
    ["overdue", "due", "due", "later", "undated"]);
  assert.equal(dueOf("2027-01-02", "2026-12-28"), "due");  // Across a year's end.
  // A thread's served state must follow from its date and today.
  refusedAt("follow_ups.threads.items[0].due", "ready", (view) => { view.follow_ups.threads.items[0].due = "due"; });
  refusedAt("follow_ups.threads.items[1].due", "ready", (view) => {
    view.follow_ups.threads.items[1].due = "later";
  });
});

test("the open list merges threads, chains and the pilot's statement, dated first and undated last", () => {
  const view = fixture("ready");
  const rows = waitingRows(view.follow_ups, view.today);
  assert.deepEqual(rows.map((row) => [row.kind, row.due, row.date]), [["thread", "later", "2026-11-20"],
    ["hypothesis", "later", "2026-12-16"], ["thread", "undated", null], ["chain", "undated", null]]);
  // A group that cannot be read gives no rows; the others are still listed.
  const invalid = fixture("ledger-invalid");
  assert.deepEqual(waitingRows(invalid.follow_ups, invalid.today).map((row) => row.kind), ["hypothesis", "chain"]);
});

// ---------------------------------------------------------------- closing a follow-up

type Call = { url: string; init: RequestInit };

async function withFetch<T>(fake: typeof fetch, run: () => Promise<T>): Promise<T> {
  const original = globalThis.fetch;
  globalThis.fetch = fake;
  try {
    return await run();
  } finally {
    globalThis.fetch = original;
  }
}
const replying = (status: number, body: unknown, seen: Call[] = []) => (async (input: RequestInfo | URL,
  init?: RequestInit) => {
  seen.push({ url: String(input), init: init ?? {} });
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}) as typeof fetch;
/** A server whose POST never answers (the request may or may not have arrived) and whose settle read answers `read`. */
const lostThen = (read: typeof fetch, seen: Call[]) => (async (input: RequestInfo | URL, init?: RequestInit) => {
  if (init?.method === "POST") {
    seen.push({ url: String(input), init });
    throw new TypeError("connection lost");
  }
  return read(input, init);
}) as typeof fetch;

/** The closing the captured settle reply holds, and the body that would have saved it. */
const saved = () => after("closing").record;
const bodyOf = (record = saved()): ClosingBody => ({ parent_note_id: record.parent_note_id, about: record.about,
  closes: record.closes.note_id, text: record.text });
const sentOf = (body: ClosingBody): Sent => ({ parent_note_id: body.parent_note_id, record_kind: "closing",
  about: body.about, text: body.text, closes: body.closes });
const posts = (seen: Call[]) => seen.filter((call) => call.init.method === "POST").length;

test("a closing is one POST with the header and the account, and a 409 carries the latest id", async () => {
  const body = bodyOf();
  assert.equal(FOLLOW_UP_HEADER, "X-Second-Order-Follow-Up");
  bindAdminAccount("local-operator-id");
  const seen: Call[] = [];
  try {
    const result = await withFetch(replying(201, { record: saved() }, seen), () => closeFollowUp(body));
    assert.deepEqual(result, { state: "saved", record: saved() });
  } finally {
    bindAdminAccount(null);
  }
  assert.equal(seen.length, 1);
  assert.equal(seen[0].url, "/api/desk/follow-ups/closings");
  assert.equal(seen[0].init.method, "POST");
  assert.deepEqual(seen[0].init.headers, { "Content-Type": "application/json", Accept: "application/json",
    "X-Second-Order-Follow-Up": "1", "X-Second-Order-Account": "local-operator-id" });
  assert.deepEqual(JSON.parse(String(seen[0].init.body)), body);
  assert.deepEqual(Object.keys(JSON.parse(String(seen[0].init.body))), ["parent_note_id", "about", "closes", "text"]);

  const run = (fake: typeof fetch) => withFetch(fake, () => closeFollowUp(body));
  const latest = "f".repeat(64);
  assert.deepEqual(await run(replying(409, { detail: "A newer note exists on this follow-up; reload", latest })),
    { state: "refused", status: 409, detail: "A newer note exists on this follow-up; reload", latest });
  assert.deepEqual(await run(replying(422, { detail: "the closing must be 1 to 2000 characters" })),
    { state: "refused", status: 422, detail: "the closing must be 1 to 2000 characters", latest: null });
  assert.deepEqual(await run(replying(404, { detail: "No follow-up about that subject is open; reload" })),
    { state: "refused", status: 404, detail: "No follow-up about that subject is open; reload", latest: null });
  assert.deepEqual(await run(replying(428, { contract: "x", code: "account_binding_required", detail: "Sign in" })),
    { state: "refused", status: 428, detail: "Sign in", latest: null });
  // A 5xx, no reply, a 409 that is not exactly {detail, latest} and a 201 that is not the sent closing prove nothing.
  assert.equal((await run(replying(500, { detail: "The local records could not be written (OSError)" }))).state,
    "unconfirmed");
  assert.deepEqual(await run(lostThen(replying(500, {}), [])), { state: "unconfirmed",
    message: "No reply arrived from the local server." });
  assert.equal((await run(replying(409, { detail: "x" }))).state, "unconfirmed");
  for (const other of [{ ...saved(), text: "TEST VALUE, not the owner's view: another closing." },
    { ...saved(), closes: { ledger: "follow-ups", note_id: "e".repeat(64) } }, { ...saved(), parent_note_id: null },
    { ...saved(), about: { kind: "comparison", id: "synthetic-annual-to-quarter" } }]) {
    assert.equal((await run(replying(201, { record: other }))).state, "unconfirmed");
  }
  assert.equal((await run(replying(201, { record: saved(), extra: 1 }))).state, "unconfirmed");
});

test("a lost reply to a closing is settled as saved from the record, with one POST sent", async () => {
  const body = bodyOf();
  const seen: Call[] = [];
  const server = lostThen(replying(200, after("closing"), seen), seen);
  assert.equal((await withFetch(server, () => closeFollowUp(body))).state, "unconfirmed");
  const settled = await withFetch(server, () => settleFollowUp(sentOf(body)));
  assert.deepEqual(settled, { state: "saved", record: saved() });
  assert.equal(posts(seen), 1);
  const read = seen.find((call) => call.init.method !== "POST")!;
  assert.equal(read.url, `/api/desk/follow-ups/after?parent=${body.parent_note_id}`);
  assert.equal(read.init.method, undefined);
});

test("a closing with a character at an end that only one of trim() and strip() removes is still recognised as saved", async () => {
  for (const [sent, stored] of atEnds()) {
    const body = { ...bodyOf(), text: sent };
    const record = { ...saved(), text: stored };
    // The 201 holds the words the server stored, which are not the words typed.
    assert.deepEqual(await withFetch(replying(201, { record }), () => closeFollowUp(body)),
      { state: "saved", record }, JSON.stringify(sent));
    // A lost reply is settled from the record, and the record is this save, never "not saved".
    const settled = await withFetch(replying(200, { ...after("closing"), record }), () => settleFollowUp(sentOf(body)));
    assert.deepEqual(settled, { state: "saved", record }, JSON.stringify(sent));
    // Other words are still another record.
    const other = { ...record, text: `${stored} again` };
    assert.deepEqual(await withFetch(replying(200, { ...after("closing"), record: other }),
      () => settleFollowUp(sentOf(body))), { state: "not_saved" });
  }
});

test("a closing that never arrived is settled as not saved, with one POST sent", async () => {
  const body = bodyOf();
  const seen: Call[] = [];
  const server = lostThen(replying(200, after("none"), seen), seen);
  assert.equal((await withFetch(server, () => closeFollowUp(body))).state, "unconfirmed");
  assert.deepEqual(await withFetch(server, () => settleFollowUp(sentOf(body))), { state: "not_saved" });
  assert.equal(posts(seen), 1);
});

test("another record after the same parent is not this save", async () => {
  const sent = sentOf(bodyOf());
  const settle = (record: unknown) => {
    const reply = { ...after("closing"), record };
    return withFetch(replying(200, reply), () => settleFollowUp(sent));
  };
  assert.deepEqual(await settle(saved()), { state: "saved", record: saved() });
  assert.deepEqual(await settle({ ...saved(), text: "TEST VALUE, not the owner's view: another closing's words." }),
    { state: "not_saved" });
  assert.deepEqual(await settle({ ...saved(), about: { kind: "event", id: "fed-monetary:0123456789abcdef0123" } }),
    { state: "not_saved" });
  assert.deepEqual(await settle({ ...saved(), closes: { ledger: "follow-ups", note_id: "e".repeat(64) } }),
    { state: "not_saved" });
  // An event note saved after the same parent is another record too.
  const note = JSON.parse(readFileSync(new URL("./fixtures/follow-up-open.json", import.meta.url), "utf8")).records[0];
  const { saved_on: _on, on_latest: _latest, differs: _differs, basis_held: _held, ...stored } = note;
  assert.deepEqual(await settle({ ...stored, parent_note_id: sent.parent_note_id, text: sent.text }),
    { state: "not_saved" });
});

test("a settle read that fails is unknown, and checking again sends no POST", async () => {
  const body = bodyOf();
  const seen: Call[] = [];
  const unreachable = lostThen((async () => { throw new TypeError("still down"); }) as typeof fetch, seen);
  assert.equal((await withFetch(unreachable, () => closeFollowUp(body))).state, "unconfirmed");
  const first = await withFetch(unreachable, () => settleFollowUp(sentOf(body)));
  assert.equal(first.state, "unknown");
  // Check again: a server error, a reply this page cannot read, a record that follows another parent and a ledger
  // that cannot be verified settle nothing.
  const reads: Call[] = [];
  for (const reply of [replying(500, { detail: "The local records could not be read (OSError)" }, reads),
    replying(200, { ...after("closing"), view_version: "follow-up-settle-0.2" }, reads),
    replying(200, { ...after("closing"), record: { ...saved(), sequence: "2" } }, reads),
    replying(200, { ...after("closing"), record: { ...saved(), parent_note_id: "d".repeat(64) } }, reads),
    replying(200, { ...after("none"), ledger: { state: "invalid", latest: null,
      problem: "The saved follow-ups are inconsistent: record 2 does not follow the one before it" } }, reads)]) {
    const again = await withFetch(reply, () => settleFollowUp(sentOf(body)));
    assert.equal(again.state, "unknown");
  }
  assert.equal(posts(seen), 1);
  assert.equal(posts(reads), 0);
  assert.equal(reads.length, 5);
  // The first record has no parent, and its settle read names none.
  const firstRead: Call[] = [];
  await withFetch(replying(200, after("none"), firstRead), () => settleFollowUp({ ...sentOf(body),
    parent_note_id: null }));
  assert.equal(firstRead[0].url, "/api/desk/follow-ups/after");
});

test("the closed list shows each closing's words and time, the copper one included", () => {
  const view = fixture("ready");
  assert.deepEqual(closedLines(view.follow_ups.closed), [{ id: view.follow_ups.closed.items[0].note_id,
    title: "Synthetic natural gas storage article", path: "/events/inbox/eia-todayinenergy%3A1bca4b2eab4d57f61838",
    closed: "Closed 11 Nov 2026, 15:00 UTC by operator",
    words: "TEST VALUE, not the owner's view: nothing is left to check.", reopened: null }]);
  // The copper thread closed from the Desk: its closing is kept in the follow-ups ledger and listed here.
  const [thread] = view.follow_ups.threads.items.splice(1, 1);
  const copper = { note_id: "a".repeat(64), parent_note_id: view.follow_ups.ledger.latest, about: thread.about,
    closes: { ledger: "copper", note_id: thread.latest_note_id },
    text: "TEST VALUE, not the owner's view: the next report answered it.", saved_at: "2026-11-12T08:30:00+00:00",
    account: { username: "operator" }, reopened: false, title: thread.title, path: thread.path };
  view.follow_ups.closed.items.unshift(copper as DeskView["follow_ups"]["closed"]["items"][number]);
  view.follow_ups.ledger.latest = copper.note_id;
  assert.equal(deskRefusal(view), null);
  const [line] = closedLines(view.follow_ups.closed);
  assert.deepEqual(line, { id: "a".repeat(64), title: "Synthetic: the annual report against the quarterly report",
    path: "/copper/comparisons/synthetic-annual-to-quarter", closed: "Closed 12 Nov 2026, 08:30 UTC by operator",
    words: "TEST VALUE, not the owner's view: the next report answered it.", reopened: null });
  view.follow_ups.closed.items[0].reopened = true;
  assert.equal(closedLines(view.follow_ups.closed)[0].reopened, "Reopened by a later note.");
  // When the copper notes cannot be read, whether it was reopened is not known, and the line says so.
  view.follow_ups.closed.items[0].reopened = null;
  view.follow_ups.closed.problem = "The copper notes could not be read on this machine, so whether a copper "
    + "follow-up was reopened is not known.";
  assert.equal(deskRefusal(view), null);
  assert.equal(closedLines(view.follow_ups.closed)[0].reopened,
    "Reopening cannot be checked: the copper notes could not be read.");
  // Only a copper closing can be not known: an event closing's notes are in the follow-ups ledger itself.
  refusedAt("follow_ups.closed.items[0].reopened", "ready", (one) => {
    one.follow_ups.closed.items[0].reopened = null;
  });
});

// ---------------------------------------------------------------- a lost note is identified by its whole request

/** The event note of the captured open follow-up as the ledger stores it, and the whole request that saved it. */
function noteSave() {
  const view = JSON.parse(readFileSync(new URL("./fixtures/follow-up-open.json", import.meta.url), "utf8"));
  const { saved_on: _on, on_latest: _latest, differs: _differs, basis_held: _held, ...record } = view.records[0];
  const sent: Sent = { record_kind: "event_note", parent_note_id: record.parent_note_id, about: record.about,
    origin: { item_id: record.about.id, content_sha256: record.basis.event.content_sha256 }, follows: record.follows,
    text: record.text, question: record.question, expectation: record.expectation, check_by: record.check_by };
  return { record, sent };
}

test("the settle read finds a note only when its whole request was sent, each field as the server stores it", async () => {
  const { record, sent } = noteSave();
  const settle = (stored: unknown, which: Sent = sent) =>
    withFetch(replying(200, { ...after("none"), record: stored }), () => settleFollowUp(which));
  assert.deepEqual(await settle(record), { state: "saved", record });
  // The same parent and the same words, with one other field: another note, never this save.
  const others: [string, unknown][] = [
    ["another version of the entry",
      { ...record, basis: { event: { ...record.basis.event, content_sha256: "e".repeat(64) } } }],
    ["a followed note", { ...record, follows: "e".repeat(64) }],
    ["another question", { ...record, question: `${record.question} Again?` }],
    ["no question", { ...record, question: null }],
    ["another expectation", { ...record, expectation: `${record.expectation} Again.` }],
    ["no expectation", { ...record, expectation: null }],
    ["another date", { ...record, check_by: "2026-11-21" }],
    ["no date", { ...record, check_by: null }],
    ["another entry", { ...record, about: { kind: "event", id: "fed-monetary:0123456789abcdef0123" } }],
  ];
  for (const [what, other] of others) assert.deepEqual(await settle(other), { state: "not_saved" }, what);
  // The words, the question and the expectation are compared after Python's str.strip(); an absent one is null.
  const spaced = { ...sent, text: ` ${record.text}\n`, question: `\u2003${record.question}`,
    expectation: `${record.expectation}\u00a0` } as Sent;
  assert.deepEqual(await settle(record, spaced), { state: "saved", record });
  const bare = { ...record, question: null, expectation: null };
  assert.deepEqual(await settle(bare, { ...sent, question: null, expectation: null } as Sent),
    { state: "saved", record: bare });
  assert.deepEqual(await settle(bare, { ...sent, question: null } as Sent), { state: "not_saved" });
});
