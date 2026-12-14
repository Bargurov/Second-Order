import { useRef, useState, type MouseEvent } from "react";
import type { SourceLine } from "../desk";
import { refreshDesk, refreshSummary, rereadAfter } from "../deskRefresh";
import "../desk.css";

export type RefreshMessage = { text: string; tone: "done" | "error"; lines: string[] };
export type Refresh = { refreshing: boolean; message: RefreshMessage | null; refresh: () => void };

/** The Desk's one Refresh (desk-refresh-0.1): one POST, naming the account the page was opened for, that requests every
 * connected feed once; when it finished and what it did in words, with a line per source; then the Desk read again. A
 * second click while it runs sends nothing; a refusal shows the server's words; a lost reply is reported as not
 * confirmed and never sent again. A page opened for another account than the one now signed in does not read the Desk
 * again, so it shows nothing the server now says under the other account's session. */
export function useRefresh(reload: () => void, sources: SourceLine[]): Refresh {
  const [refreshing, setRefreshing] = useState(false);
  const [message, setMessage] = useState<RefreshMessage | null>(null);
  const busy = useRef(false);
  const refresh = async () => {
    if (busy.current) return;
    busy.current = true;
    setRefreshing(true);
    setMessage(null);
    const result = await refreshDesk();
    busy.current = false;
    setRefreshing(false);
    setMessage(result.state === "done" ? refreshSummary(result.reply, sources)
      : { text: `${result.state === "failed" ? "The refresh did not complete" : "The refresh is not confirmed"}: `
        + result.message, tone: "error", lines: [] });
    if (rereadAfter(result)) reload();
  };
  return { refreshing, message, refresh: () => { void refresh(); } };
}

/** The one Refresh, always in the page's own words. The header's is the page's `data-refresh`; the copy a family's action
 * shows inside the sources fold is `data-refresh-fold`, so the header's stays the only `data-refresh`. */
export function RefreshButton({ refresh, fold = false }: { refresh: Refresh; fold?: boolean }) {
  return (
    <button type="button" className="desk-button" disabled={refresh.refreshing} onClick={refresh.refresh}
            {...(fold ? { "data-refresh-fold": "" } : { "data-refresh": "" })}>
      {refresh.refreshing ? "Refreshing…" : "Refresh"}</button>
  );
}

/** The outcome of the last refresh made on this page, one line under the header; its per-source lines are in the
 * sources fold, which the link opens. */
export function RefreshOutcome({ message, onSources }: { message: RefreshMessage | null;
  onSources: (event: MouseEvent<HTMLAnchorElement>) => void }) {
  if (message === null) return null;
  return (
    <div className={`desk-message${message.tone === "error" ? " is-error" : ""}`} data-refresh-outcome={message.tone}
         role={message.tone === "done" ? "status" : "alert"}>
      <p>{message.text}
        {message.lines.length > 0 && <>{" "}<a href="#desk-sources" onClick={onSources}>Sources and data ›</a></>}</p>
    </div>
  );
}

/** The per-source lines of the last refresh made on this page, inside the sources fold. */
export function RefreshLines({ message }: { message: RefreshMessage | null }) {
  if (message === null || message.lines.length === 0) return null;
  return (
    <div className="desk-refresh-lines" data-refresh-lines={message.lines.length}>
      <h3>The refresh made on this page</h3>
      <ul>{message.lines.map((line) => <li key={line}>{line}</li>)}</ul>
    </div>
  );
}
