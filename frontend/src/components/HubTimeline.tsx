import type { TimelineEntry } from "../dataHub";
import { kindLabel, shortId, showTime, windowLine } from "../dataHubShow";
import { TERMS_NOTE, emptyTimelineNote, timeLabel, timelineStateLine } from "../dataHubText";
import "../dataHub.css";

const ms = (value: string): number => {
  const t = Date.parse(/^\d{4}-\d{2}$/.test(value) ? `${value}-01` : value);
  return Number.isFinite(t) ? t : NaN;
};

/** The four times of one vintage, each on its own line and each from its own field; a null time has no line. The
 * server's Last-Modified and the package's prepared stamp are their own lines, never a publication date. A CBS month
 * version's line is the month it holds, never a requested window. */
export function VintageTimes({ entry, firstHeld }: { entry: TimelineEntry; firstHeld?: string | null }) {
  const lines: [string, string][] = [];
  const span = windowLine(entry.kind, entry.window);
  if (span !== null) lines.push(["window", span]);
  if (entry.published !== null) {
    lines.push(["published", `${timeLabel("published", showTime(entry.published))}${entry.published_basis ? ` (${entry.published_basis})` : ""}`]);
  }
  lines.push(["retrieved", timeLabel("retrieved", showTime(entry.retrieved_at))]);
  if (firstHeld) lines.push(["first_held", timeLabel("first_held", showTime(firstHeld))]);
  if (entry.server_last_modified !== null) lines.push(["server", timeLabel("server_last_modified", entry.server_last_modified)]);
  if (entry.provider_prepared !== null) lines.push(["prepared", timeLabel("provider_prepared", entry.provider_prepared)]);
  return <ul className="dh-times">{lines.map(([key, text]) => <li key={key} data-time={key}>{text}</li>)}</ul>;
}

/** What was held when: one row per vintage, its window as a bar and its retrieval as a mark; a row that holds no value
 * names its state and its own stored problem. An empty timeline is worded by the series' state. */
export function HubTimeline({ timeline, familyId, state, selectedId, againstId }: {
  timeline: TimelineEntry[]; familyId: string; state: string; selectedId: string | null; againstId: string | null;
}) {
  if (timeline.length === 0) return <p className="dh-note" data-timeline="none">{emptyTimelineNote(state)}</p>;
  const stamps = timeline.flatMap((e) => [ms(e.retrieved_at), ...(e.window ? [ms(e.window[0]), ms(e.window[1])] : [])])
    .filter(Number.isFinite);
  const lo = Math.min(...stamps);
  const hi = Math.max(...stamps);
  const at = (t: number) => (hi === lo ? 0 : ((t - lo) / (hi - lo)) * 100);
  return (
    <ol className="dh-timeline" aria-label="What was held when">
      {timeline.map((entry) => {
        const w = entry.window;
        const from = w ? at(ms(w[0])) : 0;
        const to = w ? at(ms(w[1])) : 0;
        return (
          <li key={entry.vintage_id} className="dh-tl-row" data-vintage={entry.vintage_id} data-state={entry.state}>
            <div className="dh-tl-id">
              <code>{shortId(entry.vintage_id)}</code>
              <span>{kindLabel(entry.kind, familyId)}</span>
              {entry.vintage_id === selectedId && <b className="dh-tag">selected</b>}
              {entry.vintage_id === againstId && <b className="dh-tag dh-tag-alt">compared</b>}
            </div>
            <div className="dh-bar" aria-hidden="true">
              {w && <i className={entry.kind === "history_file" || entry.kind === "package" ? "alt" : ""}
                       style={{ left: `${from}%`, width: `${Math.max(to - from, 0.8)}%` }} />}
              <em style={{ left: `${Math.min(at(ms(entry.retrieved_at)), 99.4)}%` }} />
            </div>
            <div className="dh-tl-cap">
              <VintageTimes entry={entry} />
              {entry.state !== "stored" && (
                <p className="dh-fault" data-timeline-state={entry.state}>{timelineStateLine(entry.state, entry.problem)}</p>)}
              {entry.record_changed && <p className="dh-fault">The record has changed since this retrieval.</p>}
              {entry.terms_changed && <p className="dh-fault" data-terms="changed">{TERMS_NOTE}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
