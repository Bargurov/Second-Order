// The Call record (/events/record): every expectation the owner saved, read from the ledgers and shown as it stands.
// Read-only: one GET, no form, no write control. The words are recordText.ts's; this page lays them out.
import { useEffect } from "react";
import { useLoad } from "../api";
import { CopyCommand } from "../components/FuelsFreshness";
import { fetchRecord, type RecordView } from "../record";
import {
  aimLine, arrivedLines, CELL_LABELS, COUNTER_NAMES, counterText, COUNTS_LABEL, COUNTS_SCOPE, nothingSavedLine, noteLines,
  noteSourceLines, PAGE_INTRO, pilotLines, SHOWCASE_APART, STAGE_TAG, verdictCell, yoursLines,
  type Part,
} from "../recordText";
import { roundPath } from "../round";
import { roundTitle, utcStamp } from "../roundText";
import { Link } from "../router";
import "../desk.css";
import "../fuels.css";
import "../round.css";
import "../record.css";

/** One piece of a cell: the page's words, the owner's words under the personal mark, the held panel, or the command. */
function PartView({ part, href = null }: { part: Part; href?: string | null }) {
  if (part.kind === "line") {
    if (part.text === "") return null;
    return <p className="rc-line" data-part={part.key}>{href !== null && part.key === "case"
      ? <Link to={href}>{part.text}</Link> : part.text}</p>;
  }
  if (part.kind === "own") {
    return (
      <div className="desk-owner" data-part={part.key}>
        <p className="desk-mark" data-mark="personal">{part.mark}</p>
        <p className="desk-own desk-words" dir="auto">{part.text}</p>
      </div>);
  }
  if (part.kind === "command") {
    return <div className="rd-command" data-refresh-command="" data-part="command"><CopyCommand command={part.text} />
    </div>;
  }
  const { lines } = part;
  return (
    <div className="rd-held" data-part="panel" data-held-saved="">
      {part.label !== null && <p className="rd-meta">{part.label}</p>}
      <p className="rd-kicker">{lines.head}</p>
      {lines.week !== null && <p className="rd-line"><b>{lines.week}</b></p>}
      {lines.change !== null && <p className="rd-line">{lines.change}</p>}
      {lines.range !== null && <p className="rd-line">{lines.range}</p>}
      {lines.problem !== null && <p className="desk-withheld">{lines.problem}</p>}
      {lines.snapshot !== null && <p className="rd-meta">{lines.snapshot}</p>}
    </div>);
}

function Parts({ parts, href = null }: { parts: Part[]; href?: string | null }) {
  return <>{parts.map((part, index) => <PartView key={`${part.key}-${index}`} part={part} href={href} />)}</>;
}

function Counts({ view }: { view: RecordView }) {
  const { counts } = view;
  return (
    <section className="rc-counts" data-counts="" aria-labelledby="rc-counts-title">
      <h2 id="rc-counts-title" className="rd-kicker">{COUNTS_LABEL}</h2>
      <ul className="rc-counters">
        {COUNTER_NAMES.map(({ name, label }) => (
          <li key={name} data-counter={name}>
            <span className="rc-count">{counterText(counts, name)}</span>
            <span className="rc-count-name">{label}</span>
            {name === "with_verdict" && <span className="rc-aim" data-aim="">{aimLine(view.aim)}</span>}
          </li>))}
      </ul>
      <p className="rd-meta" data-counts-scope="">{COUNTS_SCOPE}</p>
      {counts.problem !== null && <p className="desk-withheld" role="status" data-counts-problem="">{counts.problem}</p>}
    </section>);
}

function Rounds({ view, now }: { view: RecordView; now: Date }) {
  const { rounds } = view;
  return (
    <section className="rc-section" data-rounds="" aria-labelledby="rc-rounds-title">
      <h2 id="rc-rounds-title">EIA weekly round · distillate stocks</h2>
      {rounds.problem !== null && <p className="desk-withheld" data-rounds-problem="">{rounds.problem}</p>}
      <ul className="rc-rows">
        {rounds.items.map((entry) => (
          <li key={entry.read.round_id} className="rc-row" data-round={entry.read.round_id} data-stage={entry.stage}>
            <p className="rc-row-title"><Link to={roundPath(entry.read.round_id)}>{roundTitle(entry.read.round_id)}</Link>
              {" "}<span className="rc-stage" data-stage-tag="">{STAGE_TAG[entry.stage]}</span></p>
            <div className="rc-cells">
              <div className="rc-cell" data-cell="yours"><p className="rc-cell-label">{CELL_LABELS.yours}</p>
                <Parts parts={yoursLines(entry, now)} /></div>
              <div className="rc-cell" data-cell="arrived"><p className="rc-cell-label">{CELL_LABELS.arrived}</p>
                <Parts parts={arrivedLines(entry, now)} /></div>
              <div className="rc-cell" data-cell="verdict"><p className="rc-cell-label">{CELL_LABELS.verdict}</p>
                <Parts parts={verdictCell(entry)} /></div>
            </div>
          </li>))}
      </ul>
    </section>);
}

function Notes({ view }: { view: RecordView }) {
  const { notes } = view;
  return (
    <section className="rc-section" data-notes="" aria-labelledby="rc-notes-title">
      <h2 id="rc-notes-title">Expectations in your notes</h2>
      {noteSourceLines(view).map((text) => <p key={text} className="rd-meta" data-notes-line="">{text}</p>)}
      <ul className="rc-rows">
        {notes.items.map((note) => (
          <li key={`${note.source}:${note.note_id}`} className="rc-row" data-note={note.note_id}
              data-source={note.source}>
            <Parts parts={noteLines(note, notes.sources)} />
          </li>))}
      </ul>
    </section>);
}

function Showcase({ view }: { view: RecordView }) {
  const { showcase } = view;
  return (
    <section className="rc-section rc-showcase" data-showcase="" aria-labelledby="rc-showcase-title">
      <h2 id="rc-showcase-title">Showcase · FOMC pilot</h2>
      <p className="rd-meta" data-showcase-apart="">{SHOWCASE_APART}</p>
      {showcase.problem !== null && <p className="desk-withheld" data-showcase-problem="">{showcase.problem}</p>}
      {showcase.pilot !== null && <>
        <p className="rd-meta" data-pilot-phase="">{showcase.pilot.phase.text}</p>
        <ul className="rc-rows">
          {showcase.pilot.statements.map((row) => (
            <li key={row.story_id} className="rc-row" data-statement={row.story_id} data-state={row.state}>
              <Parts parts={pilotLines(row)} href={row.path} />
            </li>))}
        </ul></>}
    </section>);
}

export function RecordPage() {
  const [loaded, reload] = useLoad<RecordView>(fetchRecord, "record");
  useEffect(() => { document.title = "Call record · Second Order"; }, []);
  if (loaded.state === "loading") return <p className="desk-loading" role="status">Reading the call record…</p>;
  if (loaded.state !== "ready") {
    return (
      <section className="state-panel" role="alert">
        <p className="kicker">Events · Call record</p>
        <h1>The call record could not be read</h1>
        <p>{loaded.message}</p>
        <p className="desk-actions"><button type="button" className="desk-button" onClick={reload}>Try again</button>
          <Link to="/" className="desk-button is-quiet">Back to Events</Link></p>
      </section>);
  }
  const view = loaded.data;
  const now = new Date(view.read_at);
  const nothing = nothingSavedLine(view);
  return (
    <article className="rd-page rc-page" data-page="record">
      <p className="rd-back"><Link to="/">‹ Events · My tracking</Link></p>
      <header className="rd-head">
        <p className="kicker">Events · Call record</p>
        <h1>Your calls</h1>
        <p className="rd-note" data-intro="">{PAGE_INTRO}</p>
        <p className="rd-meta" data-read-at="">As read {utcStamp(view.read_at)}</p>
      </header>
      <Counts view={view} />
      {nothing !== null && <p className="rd-line" data-nothing-saved="">{nothing}</p>}
      <Rounds view={view} now={now} />
      <Notes view={view} />
      <hr className="rc-rule" />
      <Showcase view={view} />
    </article>);
}
