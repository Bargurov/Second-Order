import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { DraftsSection } from "../components/DraftReview";
import { EventIntake } from "../components/EventIntake";
import { fetchInbox, type InboxItem } from "../inbox";
import { Link } from "../router";
import { backFromAnalyze, tabStorage } from "../manualEventReturn";
import { requestedEntry } from "../routes";
import "../analyze.css";

const order = (i: number) => ({ "--i": i }) as CSSProperties;

type Entry =
  | { state: "none" }
  | { state: "loading" }
  | { state: "ready" }
  | { state: "missing" }
  | { state: "error"; message: string };

/**
 * Analyze an event and the saved drafts, apart from the Event Inbox. Empty at /events/analyze; from one inbox entry at
 * ?inbox=<id>, read again from the saved inbox (current, retained or imported) so a reload keeps it; with a draft open
 * for review at ?draft=<id>. The link back returns to the Events home, which restores the reader's place from the note
 * it left when Analyze was chosen, or to a manual event's page when that page left its note (backFromAnalyze). Reading
 * the entry requests nothing beyond the local inbox.
 */
export function AnalyzePage({ search }: { search: string }) {
  const [prepared, setPrepared] = useState<{ id: string; revision: number } | null>(null);
  // The entry named by the address (a new nonce per reading), handed to the form as its prefill.
  const [chosen, setChosen] = useState<{ nonce: number; item: InboxItem } | null>(null);
  const [entry, setEntry] = useState<Entry>({ state: "none" });
  const entryId = requestedEntry(search);
  // The event page's note, when Analyze was opened from it: the way back leads to that event, else to the Events home.
  // Read again whenever the address names another entry (the page stays mounted when the top bar's Analyze an event
  // empties the form), so the link follows the report on screen.
  const back = useMemo(() => backFromAnalyze(tabStorage(), entryId), [entryId]);
  useEffect(() => {
    document.title = "Analyze an event · Second Order";
  }, []);
  useEffect(() => {
    if (entryId === null) {
      setEntry({ state: "none" });
      return;
    }
    const controller = new AbortController();
    setEntry({ state: "loading" });
    fetchInbox(controller.signal).then((loaded) => {
      if (loaded.state !== "ready") {
        setEntry({ state: "error", message: "message" in loaded ? loaded.message : "" });
        return;
      }
      const { items, retained = [], imported = [] } = loaded.data;
      const item = [...items, ...retained, ...imported].find((candidate) => candidate.id === entryId);
      if (!item) {
        setEntry({ state: "missing" });
        return;
      }
      setEntry({ state: "ready" });
      setChosen((current) => ({ nonce: (current?.nonce ?? 0) + 1, item }));
    }, () => {});
    return () => controller.abort();
  }, [entryId]);

  return (
    <>
      <p className="analyze-back-row reveal" style={order(3)}>
        <Link className="analyze-back" to={back.href}>{back.label}</Link>
      </p>
      {entry.state === "loading" && (
        <p className="analyze-entry-state is-loading" role="status">Reading the entry from the local inbox…</p>
      )}
      {entry.state === "missing" && (
        <p className="analyze-entry-state" role="status">
          This entry is not held in the local inbox or its archive any more, so the form starts empty.
        </p>
      )}
      {entry.state === "error" && (
        <p className="analyze-entry-state is-error" role="alert">
          The entry could not be read from the local inbox{entry.message ? `: ${entry.message}` : ""}. The form starts
          empty.
        </p>
      )}
      <EventIntake style={order(4)} prefill={chosen} onPrepared={(id) => {
        setPrepared((current) => ({ id, revision: (current?.revision ?? 0) + 1 }));
      }} />
      <DraftsSection search={search} prepared={prepared} style={order(5)} />
    </>
  );
}
