// The sources fold's summary (spec 6): when each feed family was last retrieved and which families need attention, in one short line.
// Pure: nothing here reads or writes anything.
import type { Family, SourceLine } from "./desk.ts";
import { lowerFirst } from "./deskNews.ts";

/** The family states that need the owner's attention (spec 6). */
const ATTENTION = ["cannot_verify", "partial_coverage", "nothing_retrieved", "refresh_due"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const pad = (value: number) => String(value).padStart(2, "0");

/** "16 Nov, 20:17 UTC". */
export function refreshStamp(iso: string): string {
  const time = new Date(iso);
  return `${time.getUTCDate()} ${MONTHS[time.getUTCMonth()]}, ${pad(time.getUTCHours())}:${pad(time.getUTCMinutes())} UTC`;
}

/** The families needing attention, by their titles without the source in brackets: "publisher feeds", "fuel prices". */
export const attentionNames = (families: Family[]): string[] => families
  .filter((family) => ATTENTION.includes(family.state))
  .map((family) => lowerFirst(family.title.replace(/\s*\([^)]*\)\s*$/, "")));

/** "2 need attention: publisher feeds, fuel prices", or null when none does. */
export const attentionLine = (names: string[]): string | null => (names.length === 0 ? null
  : `${names.length} ${names.length === 1 ? "needs" : "need"} attention: ${names.join(", ")}`);

const FEED_FAMILIES = [{ id: "official-feeds", words: "official feeds" }, { id: "publisher-feeds", words: "publisher feeds" }] as const;

/** A feed family's last successful retrieval and what its members' latest attempts were (spec 1.5, D2). */
export type FamilyRetrieval = { id: "official-feeds" | "publisher-feeds"; words: "official feeds" | "publisher feeds";
  state: "read" | "not_enabled" | "cannot_read"; retrieved_at: string | null;
  failed: number; not_requested: number; unreadable: number; never_requested: number };

/** Each feed family present, official then publisher: the newest `requested_at` among its held members (a failed or
 * skipped request never moves it) and the counts of its members' source lines by state. */
export function familyRetrievals(families: Family[], sources: SourceLine[]): FamilyRetrieval[] {
  const retrievals: FamilyRetrieval[] = [];
  for (const { id, words } of FEED_FAMILIES) {
    const family = families.find((one) => one.id === id);
    if (family === undefined) continue;
    let newest: string | null = null;
    for (const member of family.members) {
      if (member.held && member.requested_at !== null
        && (newest === null || Date.parse(member.requested_at) > Date.parse(newest))) newest = member.requested_at;
    }
    const count = (state: string) => family.members
      .filter((member) => sources.some((line) => line.key === member.id && line.state === state)).length;
    retrievals.push({ id, words, state: family.state === "not_enabled" || family.state === "cannot_read" ? family.state : "read",
      retrieved_at: newest, failed: count("failed"), not_requested: count("not_requested"),
      unreadable: count("unreadable"), never_requested: count("never_refreshed") });
  }
  return retrievals;
}

/** "a", "a and b", "a, b and c". */
const joinAnd = (parts: string[]): string => (parts.length < 2 ? parts.join("")
  : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`);

/** "official feeds retrieved 16 Nov, 20:17 UTC, 1 failed at their last attempt, 1 never requested". */
export function retrievalWords(retrieval: FamilyRetrieval): string {
  if (retrieval.state === "not_enabled") return "publisher feeds not read on this server";
  if (retrieval.state === "cannot_read") return `${retrieval.words} cannot be read`;
  let words = retrieval.retrieved_at === null ? `${retrieval.words} never retrieved`
    : `${retrieval.words} retrieved ${refreshStamp(retrieval.retrieved_at)}`;
  const attempt: string[] = [];
  if (retrieval.failed > 0) attempt.push(`${retrieval.failed} failed`);
  if (retrieval.not_requested > 0) attempt.push(`${retrieval.not_requested} not requested`);
  if (retrieval.unreadable > 0) attempt.push(`${retrieval.unreadable} with an unreadable record`);
  if (attempt.length > 0) words += `, ${joinAnd(attempt)} at their last attempt`;
  if (retrieval.never_requested > 0) words += `, ${retrieval.never_requested} never requested`;
  return words;
}

/** The home header's line, naming only the families with a retrieval; null when none has one. */
export function headerRetrieval(retrievals: FamilyRetrieval[]): string | null {
  const named = retrievals.filter((one) => one.state === "read" && one.retrieved_at !== null)
    .map((one) => `${one.words} ${refreshStamp(one.retrieved_at as string)}`);
  return named.length === 0 ? null : `Last retrieved: ${named.join(" · ")}`;
}
