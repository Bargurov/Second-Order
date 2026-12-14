// The Desk's one Refresh (desk-refresh-0.1): the single admin POST that requests every connected feed once, read
// fail-closed, and what it did in words, with the time it finished. With accounts the POST names the administrator
// this page was opened for (adminApi.accountBinding), so a page left open after another sign-in in this browser is
// refused by the server (account_changed) before anything is reserved or requested, instead of refreshing as the
// account now signed in; a server without accounts binds nothing. A reply that is lost is reported as unconfirmed and
// never sent again.
import { accountBinding } from "./admin/adminApi.ts";
import type { SourceLine } from "./desk.ts";
import { refreshStamp } from "./deskSources.ts";
import { refreshLines, type InboxSource, type InboxView } from "./inbox.ts";

export const DESK_REFRESH_VERSION = "desk-refresh-0.1";
export const DESK_REFRESH_HEADER = "X-Second-Order-Desk-Refresh";
const OUTCOMES = ["ok", "failed", "not_requested", "skipped_unreadable"];

export type RefreshRow = NonNullable<InboxView["refreshed"]>[number];
export type DeskRefresh = { refresh_version: string; inbox: RefreshRow[]; publishers: RefreshRow[] | null;
  publishers_note: string | null; finished_at: string };
/** A time as the server states it: an ISO date and time with its offset (Z or ±hh:mm). */
const STAMP = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/;
/** `accountChanged`: the page was opened for another account than the one now signed in on this browser. */
export type DeskRefreshResult = { state: "done"; reply: DeskRefresh }
  | { state: "failed" | "unconfirmed"; message: string; accountChanged?: true };

const isRec = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null
  && !Array.isArray(value);

function rowsRefusal(rows: unknown, place: string): string | null {
  if (!Array.isArray(rows)) return `${place}: is not a list`;
  for (const row of rows) {
    if (!isRec(row) || typeof row.source !== "string" || typeof row.outcome !== "string" || !OUTCOMES.includes(row.outcome)) {
      return `${place}: holds a row that is not shaped as expected`;
    }
    if (row.acquisition !== undefined && row.acquisition !== null && !isRec(row.acquisition)) {
      return `${place}: holds a row whose request record is not shaped as expected`;
    }
  }
  return null;
}

/** Why a served refresh reply cannot be read, naming the place (never a value), or null when it can. */
export function deskRefreshRefusal(body: unknown): string | null {
  if (!isRec(body)) return "reply: is not an object";
  if (body.refresh_version !== DESK_REFRESH_VERSION) return "refresh_version: is not the version this page reads";
  const inbox = rowsRefusal(body.inbox, "inbox");
  if (inbox !== null) return inbox;
  if (body.publishers !== null) {
    const publishers = rowsRefusal(body.publishers, "publishers");
    if (publishers !== null) return publishers;
  }
  if (body.publishers_note !== null && typeof body.publishers_note !== "string") return "publishers_note: is not text";
  const finished = body.finished_at;
  if (typeof finished !== "string" || !STAMP.test(finished) || Number.isNaN(Date.parse(finished))) {
    return "finished_at: is not a time with its offset";
  }
  return null;
}

const detailOf = (body: unknown, status: number): string => (isRec(body) && typeof body.detail === "string"
  ? body.detail : `Unexpected response (${status}).`);

/** The one explicit refresh: one POST naming the page's account, no retry. A lost or unreadable reply is unconfirmed; a
 * refusal is failed, in the server's words, and one for a page opened for another account says so (accountChanged). */
export async function refreshDesk(): Promise<DeskRefreshResult> {
  let response: Response;
  try {
    response = await fetch("/api/desk/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", [DESK_REFRESH_HEADER]: "1",
                 ...accountBinding() },
      body: "{}",
    });
  } catch {
    return { state: "unconfirmed", message: "No reply arrived from the local server; nothing was retried. Read the "
      + "Desk again to see what it holds." };
  }
  const body: unknown = await response.json().catch(() => null);
  if (response.status === 401 && isRec(body) && body.code === "account_changed") {
    return { state: "failed", message: detailOf(body, response.status), accountChanged: true };
  }
  if (!response.ok) return { state: response.status >= 500 ? "unconfirmed" : "failed",
    message: detailOf(body, response.status) };
  const refusal = deskRefreshRefusal(body);
  return refusal === null ? { state: "done", reply: body as DeskRefresh }
    : { state: "unconfirmed", message: `The refresh result could not be read by this page (${refusal}).` };
}

/** Whether the page reads again after a refresh: always, except after a refusal for another account, which reads nothing
 * (what the server now says belongs to the other account's session). */
export const rereadAfter = (result: DeskRefreshResult): boolean => !(result.state === "failed" && result.accountChanged);

/** What the one refresh did: when it finished ("Refresh finished 17 Nov, 09:42 UTC."), a sentence, its tone and a line
 * per source in the inbox page's words. "Each feed was requested once" only when every feed was; otherwise "Feeds
 * requested: n updated, m not requested, k did not refresh". A feed skipped for its unreadable record did not refresh
 * and was not requested. */
export function refreshSummary(reply: DeskRefresh, sources: SourceLine[]): { text: string; tone: "done" | "error";
  lines: string[] } {
  const rows = [...reply.inbox, ...(reply.publishers ?? [])];
  const updated = rows.filter((row) => row.outcome === "ok").length;
  const notRequested = rows.filter((row) => row.outcome === "not_requested").length;
  const skipped = rows.filter((row) => row.outcome === "skipped_unreadable").length;
  const failed = rows.length - updated - notRequested;  // A failed request, or a feed skipped.
  const requested = rows.length - notRequested - skipped;
  const parts = [updated ? `${updated} updated` : "", failed ? `${failed} did not refresh` : ""].filter(Boolean);
  const text = `Refresh finished ${refreshStamp(reply.finished_at)}. `
    + (requested === 0 ? "No feed was requested."
    : notRequested + skipped === 0 ? `Each feed was requested once: ${parts.join(", ")}.`
      : `Feeds requested: ${updated} updated${notRequested ? `, ${notRequested} not requested` : ""}`
        + `${failed ? `, ${failed} did not refresh` : ""}.`)
    + (reply.publishers_note ? ` ${reply.publishers_note}` : "");
  return { text, tone: failed ? "error" : "done",
    lines: refreshLines(rows, sources.map((s) => ({ key: s.key, label: s.label })) as InboxSource[]) };
}
