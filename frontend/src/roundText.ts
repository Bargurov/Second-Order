// The round page's words and times (spec sections 4, 6 and 7, and the call record's 5.2 to 5.7): every time computed
// from its instant with Intl.DateTimeFormat (New York, UTC, Israel), never from the offset a file wrote; each time in
// its lane (yours, published by EIA, retrieved here) and saying what it is (scheduled, a stated day with no clock, or
// recorded); each state's sentence; the panel of what was held; the figure beside the expectation, never compared with
// it; the verdict's words, never counted. Pure functions of a reply round.ts has read; nothing here requests anything.
import { formatDay } from "./format.ts";
import { positionText } from "./fuelsWeeklyText.ts";
import { ROUND_ID, type DataState, type FileSource, type HeldWhenSaved, type Range, type RoundItem, type RoundRecord,
  type RoundState, type RoundView, type Shown, type ThreadRecord, type VerdictWord } from "./round.ts";

const BEHIND_DAYS = 13;  // fuels_weekly_view.BEHIND_DAYS
const SERIES_NAMES: Record<string, string> = { WDISTUS1: "distillate stocks" };
const ms = (iso: string) => Date.parse(iso);

// ---------------------------------------------------------------- the times

const NEW_YORK = "America/New_York";
const ISRAEL = "Asia/Jerusalem";
const formats = new Map<string, Intl.DateTimeFormat>();
function partsOf(iso: string, zone: string): Record<string, string> {
  let format = formats.get(zone);
  if (format === undefined) {
    format = new Intl.DateTimeFormat("en-US", { timeZone: zone, weekday: "short", day: "numeric", month: "short",
      year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    formats.set(zone, format);
  }
  return Object.fromEntries(format.formatToParts(new Date(iso)).map((part) => [part.type, part.value]));
}
const clockOf = (iso: string, zone: string) => {
  const parts = partsOf(iso, zone);
  return `${parts.hour}:${parts.minute}`;
};
const dayIn = (iso: string, zone: string) => {
  const parts = partsOf(iso, zone);
  return `${parts.weekday} ${parts.day} ${parts.month} ${parts.year}`;
};

/** "09:30": the instant's time in New York, whatever offset the text was written with. */
export const newYorkTime = (iso: string): string => clockOf(iso, NEW_YORK);
export const utcTime = (iso: string): string => clockOf(iso, "UTC");
export const israelTime = (iso: string): string => clockOf(iso, ISRAEL);

/** "Wed 4 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel": a scheduled time as EIA states it, then in UTC and
 * in Israel, each computed from the instant; a day that differs from New York's is named beside its time. */
export function scheduleLine(iso: string): string {
  const day = dayIn(iso, NEW_YORK);
  const other = (zone: string) => (dayIn(iso, zone) === day ? ""
    : ` (${dayIn(iso, zone).replace(/ \d{4}$/, "")})`);
  return `${day}, ${newYorkTime(iso)} New York · ${utcTime(iso)} UTC${other("UTC")} · ${israelTime(iso)} Israel`
    + other(ISRAEL);
}

/** "Wed 18 Nov 2026, 05:56 UTC". */
export const utcStamp = (iso: string): string => `${dayIn(iso, "UTC")}, ${utcTime(iso)} UTC`;
/** "Wed 4 Nov 2026, 15:30 UTC (scheduled)": a time a schedule gives, never one that was recorded. */
export const scheduledStamp = (iso: string): string => `${utcStamp(iso)} (scheduled)`;
/** "Wed 4 Nov 2026": a day as a file states it (a day, no time). */
const releaseDay = (day: string) => dayIn(`${day}T12:00:00Z`, "UTC");
/** "Wed 4 Nov 2026 (date only)": a day stated without a time, never shown with a clock. */
export const dateOnly = (day: string): string => `${releaseDay(day)} (date only)`;
/** 00:00 New York on the day: where a stated day stands when the times are put in order (never shown). */
function newYorkMidnight(day: string): string {
  for (const hours of [4, 5]) {
    const iso = new Date(Date.parse(`${day}T0${hours}:00:00Z`)).toISOString();
    const parts = partsOf(iso, NEW_YORK);
    if (parts.hour === "00" && parts.minute === "00" && dayIn(iso, NEW_YORK) === releaseDay(day)) return iso;
  }
  return `${day}T05:00:00.000Z`;
}

/** "18 h 20 min", "7 d 18 h 20 min", "1 min": a span in whole minutes. */
export function durationText(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  if (minutes < 1) return "less than a minute";
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  return [days ? `${days} d` : "", days || hours ? `${hours} h` : "", `${minutes % 60} min`].filter(Boolean).join(" ");
}

// ---------------------------------------------------------------- what the page says

export const STATE_TAG: Record<RoundState, string> = {
  planned: "Planned", open: "Open", expectation_recorded: "Expectation recorded", postponed: "Postponed",
  already_held: "Already held", waiting: "Waiting for the figure", behind: "Behind", no_value: "No value",
  withheld: "Withheld", figure_held: "Figure held", not_held: "Not held", closed: "Closed",
  not_in_file: "Not in the schedule files",
};
export const MISSED = "No expectation was recorded before the scheduled time";
export const PUBLICATION = "Publication time not known";
export const NOT_HELD_HERE = "This week is not held here";
/** The waiting state's sentence, before the refresh command. */
export const NOT_HELD_YET = "Not held yet. Run the refresh command:";
export const HELD_BEFORE = "A verified weekly snapshot retrieved before this expectation was saved holds the week, so "
  + "it is not shown as saved before the figure was held.";
export const SIDE_BY_SIDE = "The page puts them side by side and does not compare them. Your closing words do.";

/** States in which the window for an expectation has not closed, and states that follow only from its close. */
const BEFORE_CLOSE: RoundState[] = ["open", "expectation_recorded", "already_held"];
const AFTER_CLOSE: RoundState[] = ["postponed", "waiting", "behind", "figure_held", "no_value"];

/** Whether the window has closed: from the state where it follows from it, else from the page's clock. */
function windowClosed(view: RoundView, now: Date): boolean {
  if (BEFORE_CLOSE.includes(view.state)) return false;
  if (AFTER_CLOSE.includes(view.state) || view.missed) return true;
  return view.round !== null && now.getTime() >= ms(view.round.window_close);
}

const until = (iso: string, now: Date) => (ms(iso) > now.getTime()
  ? `, in ${durationText((ms(iso) - now.getTime()) / 1000)}` : "");

/** "EIA weekly: distillate stocks, week ending Fri 30 Oct 2026", from the round's id. */
export function roundTitle(id: string): string {
  const [, series, week] = ROUND_ID.exec(id) as RegExpExecArray;
  return `EIA weekly: ${SERIES_NAMES[series] ?? series}, week ending Fri ${formatDay(week)}`;
}

/** What the window's close is (spec section 3, A7): the first scheduled time, or a move to an earlier time when EIA
 * moved the release earlier, since the window closes at the earliest time the release was ever scheduled for. */
export const closeName = (view: RoundView): string => (view.round === null
  || ms(view.round.window_close) === ms(view.round.scheduled) ? "the first scheduled time"
  : "the earlier time the release was moved to");

/** What a close a note was saved against is: the round's first scheduled time when it is that instant, else the
 * window's close (a move earlier, or a time the file no longer gives). */
const savedAgainst = (view: RoundView, close: string): string => (view.round !== null
  && ms(close) === ms(view.round.scheduled) ? "the first scheduled time" : "the window's close");

/** "18 h 20 min before the first scheduled time, Wed 4 Nov 2026, 15:30 UTC": the expectation of record's lead, against
 * the close it was saved against. */
export function leadLine(view: RoundView): string | null {
  const record = view.expectation_of_record;
  if (record === null) return null;
  return `${durationText(record.lead_seconds)} before ${savedAgainst(view, record.basis.window_close)}, `
    + scheduledStamp(record.basis.window_close);
}

/** The file a round's times come from, in words. */
export const scheduleFileName = (view: RoundView): "the standing round file" | "the trial file" =>
  view.schedule_file === "standing" ? "the standing round file" : "the trial file";

/** The round page's kicker: the file the round is in and its number. */
export function roundKicker(view: RoundView): string {
  const round = view.round;
  if (view.schedule_file === "standing") return `Release · standing weekly round · round ${round?.round}`;
  if (view.schedule_file === "trial") {
    return `Release · expectation trial · round ${round?.round}${view.trial.status === "approved" ? " of 2" : ""}`;
  }
  return "Release";
}

/** The state's sentence (spec section 7); the countdown is the page clock's, shown only before its time. */
export function stateLine(view: RoundView, now: Date): string {
  const round = view.round;
  const firstHeld = view.figure.first_held?.retrieved_at;
  // EIA's null is said; a value withheld from an entry that does not verify is never sent, so only its time is said
  // here (the times list says why).
  const heldWithout = view.figure.first_held?.value_state === "no_value" ? " without a value" : "";
  const closing = view.thread.records.at(-1);
  switch (view.state) {
    case "planned":
      return `Planned: ${scheduleFileName(view)} is still proposed, so nothing can be saved for a round until it is approved.`;
    case "open":
      return `Expectation not recorded · the window closes ${scheduledStamp(round!.window_close)}`
        + until(round!.window_close, now);
    case "expectation_recorded":
      return `Expectation recorded before the scheduled time · the window closes ${scheduledStamp(round!.window_close)}`
        + until(round!.window_close, now);
    case "postponed":
      return `The window closed at ${closeName(view)} · the figure is expected after ${scheduledStamp(round!.expected_at)}`
        + until(round!.expected_at, now);
    case "already_held": return `Held before the scheduled time: check the time in ${scheduleFileName(view)}`;
    case "waiting": return NOT_HELD_YET;
    case "behind": {
      const newest = view.figure.newest_without_week?.retrieved_at;
      return `Behind: the newest snapshot, retrieved ${newest ? formatDay(newest) : "on a day not recorded"}, does not `
        + `hold this week, more than ${BEHIND_DAYS} days after the week ended. At least one weekly release is missing `
        + "here.";
    }
    case "no_value":
      return `${view.figure.problem}${firstHeld ? ` First held${heldWithout} ${utcStamp(firstHeld)}.` : ""}`;
    case "withheld": return view.figure.problem ?? "";
    case "figure_held": return "Figure held. Close the round in your own words when you are ready.";
    case "not_held": return `EIA did not publish this release: ${round?.not_held?.reason ?? ""}`;
    case "closed":
      return `Closed ${closing ? utcStamp(closing.saved_at) : ""}. A note saved now opens the round again.`;
    default: return "This round is no longer in the schedule files; its saved records are shown as they are.";
  }
}

export type TimeRow = { key: string; label: string; value: string; note: string | null };
/** One instant in its lane: yours (saved, closed), published by EIA (its stated day and its schedule) or retrieved
 * here; scheduled and date-only rows carry a visible tag, a recorded one none. `at` orders the rows and is never shown
 * for a stated day. */
export type LaneRow = TimeRow & { lane: "yours" | "published" | "retrieved";
  timing: "scheduled" | "date_only" | "recorded"; tag: "Scheduled" | "Date only" | null; at: string };
export const LANE_NAMES = { yours: "Yours", published: "Published by EIA", retrieved: "Retrieved here" } as const;
const LANE_ORDER = { published: 0, retrieved: 1, yours: 2 } as const;
export const HISTORY_FILE_WHY = "EIA's history file states the release day; the API states none.";
const PUBLICATION_NOTE = "EIA's API gives no publication date; none is inferred, and a scheduled time is never put in "
  + "its place";

/** What the first value held is (A28), when a snapshot before it held the week without a value: EIA's null, or a
 * value withheld under the source record's earlier terms. */
const firstValueNote = (view: RoundView) => (view.figure.first_held?.value_state === "no_value"
  ? "the first snapshot holding a number for the week"
  : "the first snapshot holding a number for the week under the source record's current terms");

/** "by your refresh, 18 h 20 min after the scheduled time": a retrieval after the round's expected time. */
const byRefresh = (view: RoundView, at: string) => (view.round !== null && ms(at) > ms(view.round.expected_at)
  ? ` · by your refresh, ${durationText((ms(at) - ms(view.round.expected_at)) / 1000)} after the scheduled time` : "");

/** The times, each in its lane and in time order (spec 5.2): EIA's schedule and stated day, the retrievals here, and
 * the owner's saves and closings. Ties go Published, Retrieved, Yours. A time that is not held is not a row: it is
 * said in words under the table (`laneGaps`). */
export function laneRows(view: RoundView, now: Date): LaneRow[] {
  const rows: LaneRow[] = [];
  const scheduled = (key: string, at: string, label: string, note: string | null) => rows.push({ key, lane: "published",
    timing: "scheduled", tag: "Scheduled", at, label, value: scheduleLine(at), note });
  const recorded = (key: string, lane: "yours" | "retrieved", at: string, label: string, note: string | null) =>
    rows.push({ key, lane, timing: "recorded", tag: null, at, label, value: utcStamp(at), note });
  const round = view.round;
  if (round !== null) {
    const source = view.trial.schedule_source;
    // "closes here" goes on the time the window closes at: the first scheduled time, or the earliest move (A7).
    const instants = [round.scheduled, ...round.moves.map((move) => move.to)].map(ms);
    const closesAt = instants.indexOf(ms(round.window_close));
    const window = `the window ${windowClosed(view, now) ? "closed" : "closes"} here`;
    scheduled("first-scheduled", round.scheduled, "First scheduled", [closesAt === 0 ? window : null, source
      ? `from ${scheduleFileName(view)}: ${source.title}` + (source.read_on ? `, read ${formatDay(source.read_on)}` : "")
      : null].filter(Boolean).join(" · ") || null);
    round.moves.forEach((move, at) => scheduled(`moved-${at}`, move.to, "Moved to", [move.reason,
      `recorded ${formatDay(move.recorded_on)}`, closesAt === at + 1 ? window : null,
      at === round.moves.length - 1 ? "the figure is expected after this" : "moved again later"]
      .filter(Boolean).join(" · ")));
  }
  if (view.publication !== null) {
    rows.push({ key: "publication", lane: "published", timing: "date_only", tag: "Date only",
      at: newYorkMidnight(view.publication.date), label: "Stated release day", value: dateOnly(view.publication.date),
      note: `${STATED_RELEASE} · ${HISTORY_FILE_WHY}` });
  }
  const { first_held: held, first_value: value } = view.figure;
  if (held !== null && held.retrieved_at !== null) {
    // Three cases kept apart (spec 6): a value shown, EIA's null, and a value withheld because its entry does not
    // verify under the current source record, whose number the server never sent.
    recorded("first-held", "retrieved", held.retrieved_at, held.value_state === "no_value"
      ? "First held without a value" : "First held", (held.value_state === "no_value"
      ? "possession, not publication; EIA gave no figure for the week then"
      : held.value_state === "withheld"
        ? `possession, not publication · the value from this snapshot is not shown: ${held.problem}`
        : "possession, not publication") + (held.source !== null ? FROM_HISTORY_FILE : "")
      + byRefresh(view, held.retrieved_at));
  }
  if (held !== null && value !== null && value.snapshot_id !== held.snapshot_id && value.retrieved_at !== null) {
    recorded("first-value", "retrieved", value.retrieved_at, "First value held", firstValueNote(view)
      + byRefresh(view, value.retrieved_at));
  }
  view.figure.revisions.forEach((one) => {
    if (one.retrieved_at !== null) recorded(`retrieved-${one.snapshot_id}`, "retrieved", one.retrieved_at,
      "Revision retrieved", `${one.from === null ? "no value" : grouped(one.from)} to `
        + `${one.value === null ? "no value" : grouped(one.value)}${byRefresh(view, one.retrieved_at)}`);
  });
  const record = view.expectation_of_record;
  if (record !== null) {
    recorded("saved", "yours", record.saved_at, "Expectation saved",
      record.held_before_saved ? "the server's clock" : "the server's clock · before the scheduled time");
    const after = record.held_when_saved.loaded_after;
    after.weeks.forEach((one) => {
      const name = `Week ending Fri ${formatDay(one.week)}`;
      if (one.rule_time !== null) {
        scheduled(`rule-${one.week}`, one.rule_time, `${name}: EIA's usual time by the standing rule`,
          "publication time not known");
      }
      rows.push({ key: `loaded-${one.week}`, lane: "retrieved", timing: "recorded", tag: null, at: one.first_loaded,
        label: `${name}: first loaded`, value: utcStamp(one.first_loaded), note: LOADED_AFTER + (one.rule_time === null
          ? "" : ` · by your refresh, ${durationText((ms(one.first_loaded) - ms(one.rule_time)) / 1000)} after the `
            + "scheduled time") });
    });
  }
  view.thread.records.forEach((one) => {
    if (one.record_kind === "closing") recorded(`closing-${one.note_id}`, "yours", one.saved_at, "Closed",
      closingLine(view, one));
  });
  return rows.map((row, at) => ({ row, at })).sort((a, b) => ms(a.row.at) - ms(b.row.at)
    || LANE_ORDER[a.row.lane] - LANE_ORDER[b.row.lane] || a.at - b.at).map(({ row }) => row);
}

/** The week ending, a line above the lanes: a day the stock is measured on, no instant in a lane. */
export function weekEndingRow(view: RoundView): TimeRow {
  const week = (ROUND_ID.exec(view.round_id) as RegExpExecArray)[2];
  return { key: "week-ending", label: "Week ending", value: `Fri ${formatDay(week)}`,
    note: "the Friday the stock is measured on (7:00 a.m. that day)" };
}

/** The times not held, in words under the lanes: no stated publication, the week not held or its first held or first
 * value's time not recorded, no expectation yet. */
export function laneGaps(view: RoundView): TimeRow[] {
  const rows: TimeRow[] = [];
  if (view.publication === null) {
    rows.push({ key: "publication", label: "Publication", value: PUBLICATION, note: PUBLICATION_NOTE });
  }
  const held = view.figure.first_held;
  const store = view.held_now;
  if (held === null) {
    rows.push({ key: "first-held", label: "First held", ...(store.store === "changed"
      ? { value: "Cannot be checked", note: store.problem }
      : view.figure.state === "withheld" ? { value: "Withheld", note: view.figure.problem }
        : store.store === "missing" ? { value: NOT_HELD_HERE, note: store.problem }
          : { value: NOT_HELD_HERE, note: `checked in ${snapshots(store.snapshots_checked)}`
            + (store.newest_retrieved_at ? `, the newest retrieved ${utcStamp(store.newest_retrieved_at)}` : "") }) });
  } else if (held.retrieved_at === null) {
    rows.push({ key: "first-held", label: "First held", value: "Time not recorded", note: "possession, not publication" });
  }
  const value = view.figure.first_value;
  if (held !== null && value !== null && value.snapshot_id !== held.snapshot_id && value.retrieved_at === null) {
    rows.push({ key: "first-value", label: "First value held", value: "Time not recorded", note: firstValueNote(view) });
  }
  if (view.expectation_of_record === null) {
    rows.push({ key: "saved", label: "Expectation saved", value: view.missed ? "Not recorded" : "No expectation yet",
      note: view.missed ? MISSED : null });
  }
  return rows;
}

/** The refresh the round page recommends: the one series from EIA's history file, which states the release day. */
export const roundRefreshCommand = (seriesId: string): string =>
  `python -m second_order fuels refresh --weekly-only --series ${seriesId} --history-file`;

const snapshots = (count: number) => `${count} verified weekly snapshot${count === 1 ? "" : "s"}`;

/** "When saved": the state of the data the expectation was saved against (its basis). */
export function whenSavedLine(data: DataState, week: string): string {
  const day = formatDay(week);
  if (data.store === "missing") return `No weekly snapshot was held on this machine, so the week ending ${day} was not `
    + "held here";
  if (data.store === "changed") return `The weekly snapshots could not be verified then: ${data.problem}`;
  return `The week ending ${day} was ${data.week_held ? "already" : "not"} held here · ${snapshots(data.snapshots_checked)}`
    + ` checked${data.newest_retrieved_at ? `, the newest retrieved ${utcStamp(data.newest_retrieved_at)}` : ""} · `
    + (data.latest_week_held ? `latest week held then: Fri ${formatDay(data.latest_week_held)}`
      : "no week of this series was held then");
}

/** One record's heading line: when it was saved, against the first scheduled time, and what its expectation is. */
export function recordLine(view: RoundView, record: ThreadRecord): string {
  if (record.record_kind === "closing") return `Closed ${utcStamp(record.saved_at)} by ${record.account.username}`;
  const role = record.expectation === null ? "no expectation"
    : record.note_id === view.expectation_of_record?.note_id ? "the expectation of record"
      : "changed before the scheduled time";
  return `Note saved ${utcStamp(record.saved_at)} · ${record.basis.timing} ${savedAgainst(view, record.basis.window_close)}`
    + ` · ${role}`;
}

/** "Saved Wed 4 Nov 2026, 15:30 UTC, by the server's clock": when a record was saved, the round page's and the call
 * record's one wording. */
export const savedAtLine = (at: string): string => `Saved ${utcStamp(at)}, by the server's clock`;
/** "Changed before the scheduled time, at …": a later expectation, listed apart and never of record. */
export const changedBeforeLine = (at: string): string => `Changed before the scheduled time, at ${utcStamp(at)}`;

const MINUS = "−";
/** "99,259": a plain decimal grouped by thousands, a negative one with a minus sign. */
export function grouped(value: string): string {
  const [whole, fraction] = value.replace(/^-/, "").split(".");
  const text = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (fraction === undefined ? "" : `.${fraction}`);
  return value.startsWith("-") ? `${MINUS}${text}` : text;
}
const magnitude = (value: string) => grouped(value.replace(/^-/, ""));

/** The line naming the history file a figure was read from: the text before the file's name, the name (a link to
 * `url`), and the text after it. */
export type SourceLine = { before: string; file: string; url: string; after: string };
export type FigureCard = { value: string; change: string; range: string | null; snapshot: string;
  revisions: string[]; newest: string | null; source: SourceLine | null };

export const STATED_RELEASE = "the release date EIA's history file states for its newest week; no time is given";
const FROM_HISTORY_FILE = " · from EIA's history file";

/** "From EIA's history file for WDISTUS1 (WDISTUS1w.xls), released Wed 4 Nov 2026 (date only) · SHA-256
 * 6170a7a4…8932 · Last-Modified from EIA's server (a file time, not a stated publication): Wed, 02 Dec 2026 15:39:05
 * GMT", the release and Last-Modified parts only when the file and the server gave them; null for a figure read from
 * EIA's API. */
export function sourceLine(seriesId: string, source: FileSource | null): SourceLine | null {
  if (source === null) return null;
  const file = source.url.slice(source.url.lastIndexOf("/") + 1);
  return { before: `From EIA's history file for ${seriesId} (`, file, url: source.url,
    after: ")" + (source.release_date !== null ? `, released ${dateOnly(source.release_date)}` : "")
      + ` · SHA-256 ${source.sha256.slice(0, 8)}…${source.sha256.slice(-4)}`
      + (source.last_modified !== null ? ` · Last-Modified from EIA's server (a file time, not a stated publication): `
        + source.last_modified : "") };
}

/** The change from the week before, in the figure card's wording; the panel says it the same way. */
function changeLine(held: Pick<Shown, "previous" | "change" | "change_problem">): string {
  const previous = held.previous;
  return held.change !== null && previous !== null && previous.value !== null
    ? (held.change.word === null ? `No change from ${grouped(previous.value)} on Fri ${formatDay(previous.week)}`
      : `A ${held.change.word} of ${magnitude(held.change.value)} from ${grouped(previous.value)} on Fri `
        + formatDay(previous.week))
    : `Change withheld: ${held.change_problem ?? "the week before is not held"}`;
}
/** The five-year range in the figure card's wording; null when the series has none. */
function rangeLine(range: Range | null): string | null {
  return range === null ? null : range.state === "computed" && range.low !== null && range.high !== null
    && range.position !== null
    ? `Five-year range for this week: ${grouped(range.low)} to ${grouped(range.high)} · ${positionText(range.position)}`
    : `Five-year range not available: ${range.problem}`;
}

/** The figure a round shows (spec section 6), or null while no value is held: the first value held, its change and
 * five-year range in that snapshot, every later revision, each from the value shown just before it, and a newest
 * snapshot that does not hold the week. */
export function figureCard(view: RoundView): FigureCard | null {
  const figure = view.figure;
  if (figure.state !== "value" || figure.first_value === null || figure.first_value.value === null) return null;
  const first = figure.first_value.value;
  const change = changeLine(figure);
  const range = rangeLine(figure.range);
  const day = (iso: string | null) => (iso ? formatDay(iso) : "a day not recorded");
  return { value: grouped(first), change, range,
    snapshot: `Snapshot shown: retrieved ${figure.first_value.retrieved_at ? utcStamp(figure.first_value.retrieved_at)
      : "at a time not recorded"}`,
    revisions: figure.revisions.map((one) => (one.value === null
      ? `The snapshot of ${day(one.retrieved_at)} gives no value for this week.`
      : `Revised in the snapshot of ${day(one.retrieved_at)}: ${one.from === null ? "no value" : grouped(one.from)} to `
        + grouped(one.value))),
    newest: figure.newest_without_week === null ? null
      : `The newest snapshot (retrieved ${day(figure.newest_without_week.retrieved_at)}) does not hold this week.`,
    source: sourceLine((ROUND_ID.exec(view.round_id) as RegExpExecArray)[1], figure.first_value.source) };
}

/** A round's short state for a line elsewhere (My tracking, the Fuels line): its state's words, never a due word. */
export function roundStateShort(item: Pick<RoundItem, "state" | "postponed" | "missed" | "expected_at">): string {
  const word = item.state === "open" ? "Expectation not recorded"
    : item.state === "postponed" && item.expected_at !== null
      ? `Postponed: the figure is expected after ${scheduledStamp(item.expected_at)}` : STATE_TAG[item.state];
  return word + (item.postponed && item.state !== "postponed" ? " · postponed" : "")
    + (item.missed ? " · no expectation recorded before the scheduled time" : "");
}

// ---------------------------------------------------------------- what was held (spec 5.3 to 5.5)

export const HELD_NOW_HEAD = "Held here now, before you write";
export const HELD_SAVED_HEAD = "Held when you saved";
export const EVIDENCE_NEW = "Changed since you tried to save: this is what is held here now.";
export const SET_MATCHES = "Matches the snapshots held here";
export const LOADED_AFTER = "loaded after you saved";
export type PanelLines = { head: string; week: string | null; change: string | null; range: string | null;
  snapshot: string | null; problem: string | null };

/** The panel's lines: the last week held with its change, range and snapshot; a value withheld and why; or why
 * nothing is held. `part` names it: before entry, or part 1 of the expectation of record. */
export function heldPanelLines(shown: Shown, part: "before" | "saved" = "before"): PanelLines {
  const head = part === "before" ? HELD_NOW_HEAD : HELD_SAVED_HEAD;
  const snapshot = shown.snapshot_id === null ? null
    : `From the snapshot retrieved ${shown.retrieved_at === null ? "at a time not recorded" : utcStamp(shown.retrieved_at)}`;
  if (shown.state === "none") return { head, week: null, change: null, range: null, snapshot: null,
    problem: shown.problem };
  if (shown.state === "withheld") return { head, week: null, change: null, range: null, snapshot,
    problem: `The latest value is not shown: ${shown.problem}` };
  return { head, week: `Last week held: Fri ${formatDay(shown.week as string)} · ${grouped(shown.value as string)} `
    + "thousand barrels", change: changeLine(shown), range: rangeLine(shown.range), snapshot, problem: null };
}

export const PANEL_RECORDED = "The panel above your note form, as the note recorded it.";
export const RECOMPUTED_01 = "Saved under release-note-0.1, which did not record what the page showed: these lines are "
  + "recomputed from the snapshots retrieved by the time you saved.";
/** What part 1's panel is: the one a release-note-0.2 note recorded, or lines recomputed for a release-note-0.1 note
 * whose set check passes; null when no panel is shown. */
export const shownFromLine = (held: HeldWhenSaved): string | null => (held.shown_from === "record" ? PANEL_RECORDED
  : held.shown_from === "recomputed" ? RECOMPUTED_01 : null);
/** "3 verified weekly snapshots held when you saved, the newest retrieved …": the snapshots part 1 was read from. */
export function heldSnapshotsLine(held: HeldWhenSaved): string {
  const newest = held.snapshots.at(-1);
  return `${snapshots(held.snapshots.length)} held when you saved${newest === undefined ? ""
    : `, the newest retrieved ${newest.retrieved_at === null ? "at a time no longer held here"
      : utcStamp(newest.retrieved_at)}`}`;
}

/** The set line beside part 1: the snapshots held now match the note's, or why that cannot be confirmed; for a
 * release-note-0.1 note whose panel cannot be recomputed, why part 1 is not shown. */
export function setLine(view: RoundView): string | null {
  const record = view.expectation_of_record;
  if (record === null) return null;
  const { set, shown } = record.held_when_saved;
  if (set.state === "matches") return SET_MATCHES;
  return shown === null ? `What was held when you saved cannot be shown: ${set.problem}`
    : `The held set cannot be confirmed now: ${set.problem}`;
}

/** The loaded-after marks: on the change when the week before was first loaded after the saving time, and the line
 * that says why they are not shown. */
export function loadedAfterMarks(view: RoundView): { change: string | null; withheld: string | null;
  weeks: string[] } {
  const after = view.expectation_of_record?.held_when_saved.loaded_after;
  if (after === undefined) return { change: null, withheld: null, weeks: [] };
  if (after.state === "withheld") return { change: null, withheld: `Loaded-after marks not shown: ${after.problem}`,
    weeks: [] };
  const previous = view.figure.previous?.week;
  const week = after.weeks.find((one) => one.week === previous);
  return { change: after.change_from_later && week !== undefined
    ? ` · from a week loaded after you saved (first loaded ${utcStamp(week.first_loaded)})` : null, withheld: null,
  weeks: after.weeks.map((one) => one.week) };
}

/** The range's weeks first loaded after the saving time, the week before excepted (its mark is on the change);
 * null when there are none. */
export function rangeLoadedAfterLine(view: RoundView): string | null {
  const weeks = loadedAfterMarks(view).weeks.filter((week) => week !== view.figure.previous?.week);
  return weeks.length === 0 ? null
    : `Range weeks ${LOADED_AFTER}: ${weeks.map((week) => `Fri ${formatDay(week)}`).join(", ")}`;
}

/** Where the five years and the value sit on a strip from the lowest to the highest of the six, padded 5% each side
 * (the lowest at 5, the highest at 95), in percent; null unless the range is computed. */
export function rangeStrip(range: Range, value: string): { low: number; high: number; value: number;
  years: { year: number; at: number }[] } | null {
  if (range.state !== "computed" || range.low === null || range.high === null) return null;
  const levels = range.weeks.map((one) => Number(one.value));
  const all = [...levels, Number(value)];
  const least = Math.min(...all);
  const most = Math.max(...all);
  const at = (level: number) => (most === least ? 50 : 5 + ((level - least) / (most - least)) * 90);
  return { low: at(Number(range.low)), high: at(Number(range.high)), value: at(Number(value)),
    years: range.weeks.map((one, index) => ({ year: one.year, at: at(levels[index]) })) };
}

/** The release-day guard's sentence, or null when it does not apply (spec 5.7). */
export function earlyReleaseLine(view: RoundView): string | null {
  const guard = view.expectation_of_record?.early_release ?? null;
  return guard === null ? null : `EIA's history file states a release on ${dateOnly(guard.release_date)}, before the `
    + `window closed on ${releaseDay(guard.close_day)}, and this expectation was saved on or after that day in New `
    + "York, so it is not shown as saved before publication.";
}

// ---------------------------------------------------------------- the verdict (spec 5.6)

export const VERDICT_TEXT: Record<VerdictWord, string> = { held: "Held", did_not_hold: "Didn't hold",
  partly: "Partly", cant_judge: "Can't judge" };
export const VERDICT_LEGEND = "Your verdict (required)";
export const VERDICT_NULL_HINT = "EIA published no value for this week, so the only verdict is Can't judge; say in "
  + "your words what was missing.";
export const NO_OBSERVATION = "No figure for this week can be judged here yet, so this closing carries your words only "
  + "and no verdict. Once the figure is held, add a note to open the round again and close it with your verdict.";
export const NOTHING_TO_JUDGE = "Nothing to judge: no expectation was recorded for this round, so the closing carries "
  + "no verdict.";
export const CONFIRM_TEXT_ONLY = "Close this round with your words only, and no verdict?";
export const confirmVerdict = (word: VerdictWord): string =>
  `Close this round with the verdict “${VERDICT_TEXT[word]}” and these words?`;
const TEXT_ONLY_CLOSING = "Closed with your words only: no figure could be judged then, so this closing carries no "
  + "verdict.";
const NOTHING_JUDGED_CLOSING = "Closed with your words only: no expectation was recorded for this round, so there "
  + "was nothing to judge.";
const OLDER_CLOSING = "Closed without a verdict: closings saved before verdicts were recorded carry none.";

/** A closing's line in the records: its verdict (of record, or a later one), words only (nothing to judge when no
 * expectation of record was saved before it), or a 0.1 closing's. */
export function closingLine(view: RoundView, record: RoundRecord): string | null {
  if (record.record_kind !== "closing") return null;
  if (record.verdict === undefined) return OLDER_CLOSING;
  if (record.verdict === null) {
    const expectation = view.expectation_of_record;
    return expectation === null || ms(expectation.saved_at) > ms(record.saved_at) ? NOTHING_JUDGED_CLOSING
      : TEXT_ONLY_CLOSING;
  }
  if (view.verdict_of_record?.closing_id === record.note_id) {
    return `Your verdict of record: ${VERDICT_TEXT[record.verdict.word]}`;
  }
  return `A later verdict, after the round was reopened: ${VERDICT_TEXT[record.verdict.word]}, `
    + `${utcStamp(record.saved_at)}. The verdict of record stays the first.`;
}

/** The verdict of record's lines: the word, what it was judged against, and what was held after it (the verdict stays
 * as saved); null without one. */
export function verdictLines(view: RoundView): { record: string; basis: string; after: string[] } | null {
  const verdict = view.verdict_of_record;
  if (verdict === null) return null;
  const snapshot = (id: string) => [view.figure.first_held, view.figure.first_value, view.figure.first_null,
    ...view.figure.revisions].find((one) => one?.snapshot_id === id)?.retrieved_at ?? null;
  const when = (iso: string | null) => (iso === null ? "at a time not recorded" : utcStamp(iso));
  const against = verdict.against;
  const basis = against.value_state === "value"
    ? `Judged against ${grouped(against.value as string)} from the snapshot retrieved ${when(snapshot(
      against.snapshot_id))}`
    : `Judged against EIA's published “no value”, from the snapshot retrieved ${when(snapshot(against.snapshot_id))}`;
  const day = (iso: string | null) => (iso ? formatDay(iso) : "a day not recorded");
  const after = verdict.revisions_after.map((one) => (one.from === null && one.value !== null
    ? `Held after your verdict: a value of ${grouped(one.value)}, from the snapshot retrieved ${when(one.retrieved_at)}. `
      + "Your verdict stays as saved."
    : `Held after your verdict: ${one.value === null ? `the snapshot of ${day(one.retrieved_at)} gives no value for this `
      + "week" : `revised in the snapshot of ${day(one.retrieved_at)}: ${one.from === null ? "no value"
      : grouped(one.from)} to ${grouped(one.value)}`}. Your verdict stays as saved.`));
  return { record: `Your verdict of record: ${VERDICT_TEXT[verdict.word]}`, basis, after };
}
