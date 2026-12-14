import type { Citation, CitationKind, VintageView } from "../dataHub";
import { shortId, showTime } from "../dataHubShow";
import { citationText } from "../dataHubText";
import { casePath } from "../hubLinks";
import { Link } from "../router";
import "../dataHub.css";

const GROUPS: [CitationKind, string][] = [
  ["manual_event", "Manual events"], ["round", "Rounds"], ["round_note", "Round notes"],
  ["freeze_binding", "Baselines bound at freeze"], ["evaluation", "Evaluations"],
];

function Cited({ citation, vintages }: { citation: Citation; vintages: VintageView[] }) {
  const measured = vintages.find((v) => v.vintage_id === citation.vintage_id);
  if (citation.kind === "manual_event") {
    // Each version shows the vintage it measured; "listed as not measured" has no vintage.
    const path = casePath(citation);
    const name = <><b>{citation.record}</b>, version {citation.version ?? "not stated"}</>;
    return (
      <li data-citation="manual_event">
        Manual event {path ? <Link to={path} data-event-case="">{name}</Link> : name}:{" "}
        {citation.vintage_id === null
          ? <>listed as not measured</>
          : <>{citation.note ? `${citation.note}; ` : ""}measured from vintage <code>{shortId(citation.vintage_id)}</code>
            {measured ? ` (retrieved ${showTime(measured.retrieved_at)})` : ""}</>}
      </li>
    );
  }
  return <li data-citation={citation.kind}>{citationText(citation)}
    {citation.vintage_id !== null && <> · vintage <code>{shortId(citation.vintage_id)}</code></>}</li>;
}

/** Where the series is used: pages, files and code; citations by kind; sources that could not be read; and the plumbing,
 * folded. */
export function HubUses({ uses, citations, plumbing, vintages }: {
  uses: string[]; citations: Citation[]; plumbing: string[]; vintages: VintageView[];
}) {
  const pages = uses.filter((u) => u.startsWith("/"));
  const files = uses.filter((u) => !u.startsWith("/"));
  const unreadable = citations.filter((c) => c.kind === "unreadable");
  return (
    <section className="dh-side" aria-labelledby="dh-uses-title">
      <h2 id="dh-uses-title">Used by</h2>
      {uses.length === 0 && citations.length === 0 && <p className="dh-note">Nothing in this repository uses this series.</p>}
      {pages.length > 0 && (
        <ul className="dh-plain" data-uses="pages">{pages.map((u) => (
          <li key={u}>{u.endsWith("/") ? <code>{u}</code> : <Link to={u}>{u}</Link>}</li>))}</ul>)}
      {files.length > 0 && <ul className="dh-plain" data-uses="files">{files.map((u) => <li key={u}><code>{u}</code></li>)}</ul>}
      {GROUPS.map(([kind, title]) => {
        const rows = citations.filter((c) => c.kind === kind);
        return rows.length === 0 ? null : (
          <div key={kind} data-citations={kind}><h3>{title}</h3>
            <ul className="dh-plain">{rows.map((c, i) => <Cited key={i} citation={c} vintages={vintages} />)}</ul></div>);
      })}
      {unreadable.length > 0 && (
        <div data-citations="unreadable"><h3>Sources that could not be read</h3>
          <ul className="dh-plain">{unreadable.map((c, i) => <li key={i}>{citationText(c)}</li>)}</ul></div>)}
      {plumbing.length > 0 && (
        <details className="dh-plumbing"><summary>Plumbing ({plumbing.length})</summary>
          <ul className="dh-plain">{plumbing.map((p) => <li key={p}><code>{p}</code></li>)}</ul></details>)}
    </section>
  );
}
