// The manual event page's words and small pure rules: what each part is called and in which order, a report line's
// times as the home shows them, a measurement row (its value in its unit, the change the server computed, the address in
// Fuels), each finding of what a version changed, the update and version lines, the before-and-after slot and the
// crack's one line. No figure is computed here: a value and a change are the server's (manual_event_view), each as
// Fuels shows it (`shown`), set in words the way the Fuels page sets its own; the update's sentence and the three times
// are the server's too, the times worded by the home's one rule (homeFeed.eventTimes). Nothing is requested.
import { formatDay, formatUtc } from "./format.ts";
import { eventUpdated } from "./homeFeed.ts";
import type { ManualEventView, MeasuredFinding, MeasuredLine, MemberView, SourceFinding, VersionChange } from "./manualEvent.ts";
import { eventHref, fuelsHref } from "./manualEventReturn.ts";
import type { NewsItem } from "./deskNews.ts";
import { changeText } from "./fuelsWeeklyText.ts";
import { changeMoney, money } from "./fuelsText.ts";

/** The page's parts, in order (spec 7): sourced claims (S), measured (P/C), not measured (M), possible explanations (E),
 * then the reports. Task 7's browser check finds each by `data-section`. */
export const PAGE_SECTIONS = [
  { key: "S", attribute: "sourced", title: "What the sources reported" },
  { key: "PC", attribute: "measured", title: "What was measured" },
  { key: "M", attribute: "not-measured", title: "Not measured yet" },
  { key: "E", attribute: "explanations", title: "Possible explanations" },
  { key: "R", attribute: "reports", title: "Reports in this event" },
] as const;

const MINUS = "−";
const withCommas = (digits: string): string => digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");

/** "103330" → "103,330"; "-1250.5" → "−1,250.5". */
function grouped(value: string): string {
  const [whole, fraction] = value.replace(/^-/, "").split(".");
  return `${value.startsWith("-") ? MINUS : ""}${withCommas(whole)}${fraction === undefined ? "" : `.${fraction}`}`;
}

const PRICE_UNIT: Record<string, string> = { usd_per_gal: "gal", usd_per_bbl: "bbl", usd_per_mmbtu: "MMBtu" };
const WEEKLY_UNIT: Record<string, string> = { kb: "kb", kb_per_day: "kb/d", kb_per_calendar_day: "kb/d", percent: "%" };
const weeklyKind = (unit: string | null): "share" | "rate" | "stock" => (unit === "percent" ? "share"
  : unit === "kb_per_day" || unit === "kb_per_calendar_day" ? "rate" : "stock");

/** A figure as Fuels shows it (the server's `shown`), in its unit: "$4.204/gal", "$3.000/gal", "$92.14/bbl", "103,330
 * kb", "17,178 kb/d", "93.5%". */
function figureWords(kind: "price" | "weekly", unit: string | null, shown: string): string {
  const name = unit ?? "";
  if (kind === "price") {
    return PRICE_UNIT[name] === undefined ? `${shown}${name === "" ? "" : ` ${name}`}` : `${money(shown)}/${PRICE_UNIT[name]}`;
  }
  const short = WEEKLY_UNIT[name] ?? name;
  return short === "%" ? `${shown}%` : `${grouped(shown)}${short === "" ? "" : ` ${short}`}`;
}

/** A cited value in its unit, as Fuels shows it (its `shown` figure, never the exact text): "$4.204/gal", "$3.000/gal",
 * "$92.14/bbl", "103,330 kb", "17,178 kb/d", "93.5%". */
export const valueWords = (line: MeasuredLine): string | null => (line.shown === null ? null
  : figureWords(line.kind, line.unit, line.shown));

/** "11 Nov 2026" for a price's day, "Week ending 6 Nov 2026" for a weekly figure. */
export const observedWords = (line: MeasuredLine): string => (line.kind === "weekly"
  ? `Week ending ${formatDay(line.observed)}` : formatDay(line.observed));

/** "3 Nov", or "3 Nov 2025" when its year is not the observation's. */
const shortDay = (day: string, observed: string): string => (day.slice(0, 4) === observed.slice(0, 4)
  ? formatDay(day).slice(0, -5) : formatDay(day));

const POSITION_WORD = { below: "Below", within: "Within", above: "Above" } as const;

/** The computed change in words, as the server gave it: a price's "−$0.619 from $4.823 on 3 Nov" (each figure as Fuels
 * shows it, a change too small to show as "+<$0.001", Fuels' changeMoney), a weekly series' "+4,071 kb on the week, a
 * build. Below the five-year range for the week, 106,263 to 124,509 kb", or why there is none; null when the server
 * computed nothing. */
export function changeWords(line: MeasuredLine): string | null {
  const computed = line.computed;
  if (computed === null) return null;
  if ("from_value" in computed) {
    return `${changeMoney({ value: computed.change, shown: computed.change_shown })} from ${money(computed.from_shown)} on `
      + shortDay(computed.from_observed, line.observed);
  }
  const kind = weeklyKind(line.unit);
  const unit = WEEKLY_UNIT[line.unit ?? ""] ?? "";
  const parts: { text: string; why: boolean }[] = [];
  if (computed.week_change !== null) {
    const word = computed.week_change.word;
    parts.push({ text: `${changeText(kind, computed.week_change.value)} on the week${word === null ? "" : `, a ${word}`}`,
      why: false });
  } else if (computed.week_change_problem !== null) parts.push({ text: computed.week_change_problem, why: true });
  const range = computed.range;
  if (range !== null) {
    if (range.state === "computed" && range.position !== null && range.low !== null && range.high !== null) {
      parts.push({ text: `${POSITION_WORD[range.position]} the five-year range for the week, ${grouped(range.low)} to `
        + `${grouped(range.high)}${unit === "" ? "" : ` ${unit}`}`, why: false });
    } else if (range.problem !== null) parts.push({ text: range.problem, why: true });
  }
  if (parts.length === 0) return null;
  const text = parts.map((part) => part.text.replace(/\.$/, "")).join(". ");
  return parts[parts.length - 1].why ? `${text}.` : text;
}

export type MeasurementRow = {
  name: string; seriesId: string; snapshot: string; observed: string; value: string | null; change: string | null;
  retrieved: string | null; state: MeasuredLine["state"]; problem: string | null; href: string; linkLabel: string;
};

/** One row of "What was measured": the series (its name, its id, the snapshot's first eight characters), the observation
 * date, the value in its unit, the computed change, when it was retrieved, and the address in Fuels for the version on
 * screen. A line that cannot be verified keeps its series and observation, shows why, and has no value. */
export function measurementRow(line: MeasuredLine, id: string, version: number): MeasurementRow {
  const price = line.kind === "price";
  return { name: line.label ?? line.series, seriesId: line.series, snapshot: line.snapshot.slice(0, 8),
    observed: observedWords(line), value: valueWords(line), change: changeWords(line),
    retrieved: line.retrieved_at === null ? null : formatUtc(line.retrieved_at), state: line.state, problem: line.problem,
    href: fuelsHref(id, version, price ? "prices" : "weekly"), linkLabel: price ? "Prices ›" : "Weekly ›" };
}

/** The crack is never a row with a figure (AGENTS.md rule 6): one line, true whatever the version cites, and the way to
 * the barrel in Fuels. */
export const crackLine = (id: string, version: number): { label: string; text: string; href: string } => ({
  label: "3-2-1 crack", text: "Shown on the Fuels page only, where it is computed from three spot prices.",
  href: fuelsHref(id, version, "barrel") });

/** One finding under "What changed from version n−1": the series by its label, its id, and its date in words ("11 Nov
 * 2026", "week ending 6 Nov 2026"), with "cited for the first time", or a corrected value's figures as Fuels shows
 * them ("3 Nov 2026: $4.823, now $4.810"); a new source by its report's title and its quote. */
export function findingWords(change: VersionChange, finding: MeasuredFinding | SourceFinding):
  { name: string; seriesId: string | null; text: string } {
  if (!("series" in finding)) return { name: finding.title, seriesId: null, text: `“${finding.quote}”` };
  const when = finding.kind === "weekly" ? `week ending ${formatDay(finding.observed)}` : formatDay(finding.observed);
  if (change.reason === "corrected_value" && finding.old !== null && finding.new !== null) {
    return { name: finding.label, seriesId: finding.series, text: `${when}: ${figureWords(finding.kind, finding.unit,
      finding.old)}, now ${figureWords(finding.kind, finding.unit, finding.new)}` };
  }
  return { name: finding.label, seriesId: finding.series, text: finding.first_time ? `${when}, cited for the first time` : when };
}

/** The two time parts of a report's line, the home's words (homeFeed.dateParts) from the view's own time fields: the
 * publisher's stated time, a date only, a stated day later than the first sighting, or why there is none; and First seen
 * where it is what places the report. */
export function memberTimes(line: MemberView): { published: string; firstSeen: string | null } {
  const seen = line.first_seen_at === null ? null : `First seen ${formatUtc(line.first_seen_at)}`;
  if (line.stated_later) {
    return { published: line.stated_day === null ? "Publication date unclear"
      : `Published ${formatDay(line.stated_day)} (stated; later than first seen)`, firstSeen: seen };
  }
  if (line.at === null || line.at_basis === "first_seen") {
    return { published: line.published !== null && line.published.state !== "unstated" ? "Publication date unclear"
      : "Publication date not stated", firstSeen: seen };
  }
  if (line.at_basis === "dated") return { published: `Published ${formatDay(line.at)} (date only)`, firstSeen: null };
  return { published: `Published ${formatUtc(line.at)}`, firstSeen: null };
}

/** "Updated 18 Nov 2026 · new observation". */
export const updateWords = (update: NonNullable<ManualEventView["update"]>): string => eventUpdated(update);

/** "Version 2 of 2". */
export const versionLine = (view: ManualEventView): string => `Version ${view.version} of ${view.latest}`;

/** The slot Before and after would attach to (not built): the anchor report and the series it would read, no figure. */
export function anchorWords(view: ManualEventView): { title: string | null; published: string | null; series: string[] } {
  const anchor = view.members.find((line) => line.ref === view.anchor.member);
  const series = [...new Set(view.measured.map((line) => line.label ?? line.series))];
  return { title: anchor?.title ?? null, published: anchor === undefined || anchor.state !== "verified" ? null
    : memberTimes(anchor).published, series };
}

/** The chain's own page, as the server gives it. */
export const chainPath = (view: ManualEventView): string => view.chain.path;

/** Each version's address, so the Versions part leads to any of them. */
export const versionLinks = (view: ManualEventView): { version: number; href: string; text: string; current: boolean }[] =>
  view.versions.map((one) => ({ version: one.version, href: eventHref(view.id, one.version), current: one.version === view.version,
    text: `Version ${one.version} · published ${formatDay(one.published_on)}${one.reviewed_on === null ? ""
      : `, reviewed ${formatDay(one.reviewed_on)}`}` }));

/** The version the address asks for: null without ?version=, the number for a whole number from 1 to 9999, "invalid" for
 * anything else (the page then says so, and reads nothing). */
export function requestedVersion(search: string): number | null | "invalid" {
  const value = new URLSearchParams(search).get("version");
  if (value === null) return null;
  return /^[1-9][0-9]{0,3}$/.test(value) ? Number(value) : "invalid";
}

export type ReportActions = {
  /** Analyze, bound to the report's own Event Inbox id (analyzeHref needs only that id). */
  analyze: boolean;
  /** Open report: the Event Inbox page, the publisher's page, or none. */
  open: { internal: string } | { external: string } | null;
  /** Follow needs the report's own page; without it, `followWhy` says why it is missing. */
  follow: string | null;
  followWhy: string | null;
  following: boolean;
};

/** Where the Desk's read is: still answering, answered, or failed. */
export type DeskState = "loading" | "ready" | "failed";

/** What one report line offers. A verified report always has Analyze; the Desk's feed item (`item`, null while the Desk
 * is read, when it could not be read or when it does not list the entry) adds the report's own page, Follow and
 * Following. A report the event cannot vouch for has no Analyze or Follow, only the item's Open report when there is one.
 * `desk` words the reason Follow is missing: none while the Desk is still being read (no reason is known yet), else
 * that the Desk failed or that its feed does not list the report. */
export function reportActions(line: MemberView, item: NewsItem | null, desk: DeskState): ReportActions {
  const open = item === null ? (line.state === "verified" && line.link !== null ? { external: line.link } : null)
    : item.internal_path !== null ? { internal: item.internal_path } : { external: item.link };
  if (line.state !== "verified") return { analyze: false, open: item === null ? null : open, follow: null, followWhy: null,
    following: false };
  if (item === null) {
    return { analyze: true, open, follow: null, following: false, followWhy: desk === "loading" ? null : desk === "failed"
      ? "Follow is not available: the Desk could not be read, so this report's own page is not known."
      : "Follow is not available: the Desk's feed does not list this report, so it has no page of its own to follow from." };
  }
  return { analyze: true, open, follow: item.follow && item.internal_path !== null ? item.internal_path : null,
    followWhy: null, following: item.followed };
}
