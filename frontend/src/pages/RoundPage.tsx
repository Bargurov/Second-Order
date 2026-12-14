import { useEffect, useRef, useState } from "react";
import { useLoad } from "../api";
import { CloseControl, type Closer } from "../components/CloseFollowUp";
import { CopyCommand } from "../components/FuelsFreshness";
import { useUnsavedGuard } from "../components/ResearchNotes";
import { useSettledSave } from "../components/settledSave";
import { formatDay } from "../format";
import { PERSONAL_MARK } from "../personalMark";
import { Link } from "../router";
import {
  canCloseRound, canExpect, canWrite, evidenceChanged, fetchRound, isRoundSent, MAX_EXPECTATION, MAX_NOTE,
  MAX_QUESTION, roundNoteBody, saveRoundClosing, saveRoundNote, sentRoundClosing, sentRoundNote, settleRound,
  type RoundNoteBody, type RoundRecord, type RoundSent, type RoundView, type Shown,
} from "../round";
import {
  changedBeforeLine, closeName, closingLine, earlyReleaseLine, EVIDENCE_NEW, figureCard, heldPanelLines, HELD_BEFORE,
  heldSnapshotsLine, HISTORY_FILE_WHY, LANE_NAMES, laneGaps, laneRows, leadLine, loadedAfterMarks, MISSED,
  rangeLoadedAfterLine, rangeStrip, recordLine, roundKicker, roundRefreshCommand, roundTitle, savedAtLine,
  scheduledStamp, setLine, shownFromLine, SIDE_BY_SIDE, STATE_TAG, stateLine, verdictLines, weekEndingRow,
  whenSavedLine, type LaneRow, type TimeRow,
} from "../roundText";
import { serverTrim } from "../serverText";
import "../desk.css";
import "../fuels.css";
import "../round.css";

const NOT_SAVED = "Not saved: the saved round notes hold no such note. Your text is kept; you may save it again.";
const NOT_CONFIRMED = "The note may or may not have been saved, and nothing is sent again automatically.";
const SYNTHETIC = "Every figure on this page comes from a made-up weekly snapshot written to check the page: these are "
  + "not EIA figures.";
const clears = (outcome: { state: string; record?: unknown }, sent: RoundSent) => outcome.state === "saved"
  && isRoundSent(outcome.record as RoundRecord, sent);

const seriesOf = (view: RoundView) => view.round?.series_id ?? (/^eia-weekly:([A-Z0-9]+):/.exec(view.round_id)?.[1]
  ?? "WDISTUS1");

/** The round's closing: the shared closing control, posting to the round ledger with the verdict the control chose
 * (round.ts closingWithVerdict) and settled from it. */
const closingOf = (body: { parent_note_id: string | null; closes: string; text: string; verdict?: unknown }) => ({
  parent_note_id: body.parent_note_id, closes: body.closes, text: body.text,
  verdict: (body.verdict ?? null) as Parameters<typeof saveRoundClosing>[1]["verdict"] });
const closerOf = (id: string): Closer => ({
  send: (body) => saveRoundClosing(id, closingOf(body)),
  sentOf: (body): RoundSent => sentRoundClosing(id, closingOf(body)),
  settle: (sent) => settleRound(sent as RoundSent), clears: (outcome, sent) => clears(outcome, sent as RoundSent),
  noun: "round", records: "round notes",
  notSaved: "Not saved: the saved round notes hold no such closing. Your words are kept; you may close it again.",
});

/** The draft lives above the form, so a reload after a save or a refusal never loses what was typed. `clear(true)`
 * keeps the expectation's words: after a save that did not send them. */
function useDraft() {
  const [text, setText] = useState("");
  const [question, setQuestion] = useState("");
  const [expectation, setExpectation] = useState("");
  const [checkBy, setCheckBy] = useState("");
  const clear = (keepExpectation = false) => {
    setText(""); setQuestion(""); setCheckBy("");
    if (!keepExpectation) setExpectation("");
  };
  const dirty = [text, question, expectation].some((value) => serverTrim(value) !== "") || checkBy !== "";
  return { text, setText, question, setQuestion, expectation, setExpectation, checkBy, setCheckBy, clear, dirty };
}
type Draft = ReturnType<typeof useDraft>;

/** Where the five years and the value sit (roundText.rangeStrip): the range's band, a tick per year, the value. */
function Strip({ shown }: { shown: Shown }) {
  const strip = shown.range !== null && shown.value !== null ? rangeStrip(shown.range, shown.value) : null;
  if (strip === null) return null;
  return (
    <div className="rd-strip" data-range-strip="" aria-hidden="true">
      <span className="rd-strip-band" style={{ left: `${strip.low}%`, width: `${strip.high - strip.low}%` }} />
      {strip.years.map((one) => <span key={one.year} className="rd-strip-year" style={{ left: `${one.at}%` }} />)}
      <span className="rd-strip-value" style={{ left: `${strip.value}%` }} />
    </div>
  );
}

/** The panel of what was held (spec 5.3): above every note form (the owner's ruling of 10 Dec), or part 1 of the
 * expectation of record. `changed`: the evidence changed after a save was tried, so this is what is held now. */
function HeldPanel({ shown, part, changed = false }: { shown: Shown; part: "before" | "saved"; changed?: boolean }) {
  const lines = heldPanelLines(shown, part);
  return (
    <div className={`rd-held${changed ? " is-changed" : ""}`} data-panel={shown.state}
         {...(part === "before" ? { "data-before-entry": "" } : { "data-held-saved": "" })}
         {...(changed ? { "data-evidence-changed": "" } : {})}>
      <p className="rd-kicker">{lines.head}</p>
      {changed && <p className="fw-flag" role="status" data-evidence-new="">{EVIDENCE_NEW}</p>}
      {lines.week !== null && <p className="rd-line"><b>{lines.week}</b></p>}
      {lines.change !== null && <p className="rd-line">{lines.change}</p>}
      {lines.range !== null && <p className="rd-line">{lines.range}</p>}
      <Strip shown={shown} />
      {lines.problem !== null && <p className="desk-withheld">{lines.problem}</p>}
      {lines.snapshot !== null && <p className="rd-meta">{lines.snapshot}</p>}
    </div>
  );
}

/** Part 1, "When you saved": the panel the note recorded (or, for a release-note-0.1 note, recomputed when the held set
 * checks) under the line saying which, the set line and the snapshots held then. */
function WhenSaved({ view }: { view: RoundView }) {
  const record = view.expectation_of_record;
  if (record === null) return null;
  const held = record.held_when_saved;
  const from = shownFromLine(held);
  return (
    <div className="rd-when-saved">
      {from !== null && <p className="rd-meta" data-shown-from={held.shown_from}>{from}</p>}
      {held.shown !== null && <HeldPanel shown={held.shown} part="saved" />}
      <p className="rd-meta" data-set-line={held.set.state}>{setLine(view)}</p>
      {held.shown !== null && <p className="rd-meta" data-held-snapshots="">{heldSnapshotsLine(held)}</p>}
    </div>
  );
}

function Expectation({ view }: { view: RoundView }) {
  const record = view.expectation_of_record;
  if (record === null) return null;
  const early = earlyReleaseLine(view);
  return (
    <section className="rd-card rd-mine" aria-labelledby="rd-mine-title" data-expectation-of-record={record.note_id}>
      <h2 id="rd-mine-title" className="rd-kicker">Your expectation of record</h2>
      <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
      <blockquote className="rd-quote desk-own" dir="auto" data-expectation="">{record.expectation}</blockquote>
      {early !== null ? <p className="desk-withheld" data-early-release="">{early}</p>
        : record.held_before_saved ? <p className="desk-withheld" data-held-before="">{HELD_BEFORE}</p>
          : <p className="rd-badge" data-saved-before="">Saved before the scheduled time</p>}
      <p className="rd-meta" data-saved-at="">{savedAtLine(record.saved_at)}</p>
      <p className="rd-meta" data-lead="">{leadLine(view)}</p>
      <p className="rd-kicker rd-when">When saved</p>
      <p className="rd-meta" data-when-saved="">{whenSavedLine(record.basis.data, record.basis.week_ending)}</p>
      <WhenSaved view={view} />
      {view.later_expectations.length > 0 && (
        <ul className="rd-later" aria-label="Changed before the scheduled time, listed apart">
          {view.later_expectations.map((one) => (
            <li key={one.note_id} data-later={one.note_id}>
              <p className="rd-meta">{changedBeforeLine(one.saved_at)}</p>
              <p className="desk-own" dir="auto">{one.expectation}</p>
            </li>))}
        </ul>)}
    </section>
  );
}

function Figure({ view }: { view: RoundView }) {
  const card = figureCard(view);
  if (card === null) return null;
  const marks = loadedAfterMarks(view);
  const range = rangeLoadedAfterLine(view);
  return (
    <section className="rd-card rd-figure" aria-labelledby="rd-figure-title" data-figure="">
      <p className="rd-kicker">The figure · first value held</p>
      <h2 id="rd-figure-title" className="rd-value">{card.value} <span className="rd-unit">thousand barrels</span></h2>
      <p className="rd-line" data-change="">{card.change}{marks.change !== null
        && <span className="rd-mark" data-loaded-after="change">{marks.change}</span>}</p>
      {card.range !== null && <p className="rd-line" data-range="">{card.range}</p>}
      {range !== null && <p className="rd-meta" data-loaded-after="range">{range}</p>}
      {marks.withheld !== null && <p className="rd-meta" data-loaded-after-withheld="">{marks.withheld}</p>}
      <p className="rd-meta" data-snapshot-shown="">{card.snapshot}</p>
      {card.source !== null && <p className="rd-meta" data-source-file="">{card.source.before}
        <a href={card.source.url} rel="noreferrer">{card.source.file}</a>{card.source.after}</p>}
      {/* In order, each from the value shown before it: A, B, A, B can give the same line twice. */}
      {card.revisions.map((line, at) => <p key={at} className="fw-flag" data-revision="">{line}</p>)}
      {card.newest !== null && <p className="fw-flag" data-newest-without="">{card.newest}</p>}
      <p className="rd-meta">U.S. ending stocks of distillate fuel oil ({view.round?.series_id ?? "WDISTUS1"}), thousand
        barrels, as EIA estimates them for the week.</p>
    </section>
  );
}

const LANES = ["published", "retrieved", "yours"] as const;

/** One time in words: its label, its value and what it is. */
function TimeText({ row, tag = null }: { row: TimeRow; tag?: string | null }) {
  return <>
    <span className="rd-time-label" data-time-label="">{row.label}</span>
    <span className="rd-time-value" data-time-value="">{row.value}</span>
    {tag !== null && <span className="rd-lane-tag" data-tag-timing="">{tag}</span>}
    {row.note !== null && <span className="rd-src">{row.note}</span>}
  </>;
}

/** The times in three lanes (spec 5.2): published by EIA (its schedule and its stated day), retrieved here, and yours,
 * one row per instant in time order, never merged; scheduled and date-only rows say so. The week ending stays a line
 * above; a time not held is said under the table. */
function LaneTimes({ view, now }: { view: RoundView; now: Date }) {
  const rows: LaneRow[] = laneRows(view, now);
  const week = weekEndingRow(view);
  return (
    <section className="rd-card rd-times" aria-labelledby="rd-times-title">
      <h2 id="rd-times-title">The times, kept apart</h2>
      <p className="rd-time-line" data-time={week.key}><TimeText row={week} /></p>
      <table className="rd-lanes" data-lanes="">
        <thead><tr>{LANES.map((lane) => <th key={lane} scope="col">{LANE_NAMES[lane]}</th>)}</tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} data-time={row.key} data-lane={row.lane} data-timing={row.timing}>
              {LANES.map((lane) => (
                <td key={lane} data-lane-name={LANE_NAMES[lane]} className={lane === row.lane ? "is-here" : "is-empty"}>
                  {lane === row.lane && <TimeText row={row} tag={row.tag} />}</td>))}
            </tr>))}
        </tbody>
      </table>
      {laneGaps(view).map((row) => <p key={row.key} className="rd-time-line" data-time={row.key}>
        <TimeText row={row} /></p>)}
    </section>
  );
}

/** The verdict of record (spec 5.6): the word, what it judged, what was held after it, and the later verdicts apart.
 * Nothing counts the words. */
function VerdictOfRecord({ view }: { view: RoundView }) {
  const lines = verdictLines(view);
  if (lines === null || view.verdict_of_record === null) return null;
  return (
    <section className="rd-card rd-verdict-record" aria-labelledby="rd-verdict-title"
             data-verdict-of-record={view.verdict_of_record.word}>
      <p className="rd-kicker">Your closing</p>
      <h2 id="rd-verdict-title">{lines.record}</h2>
      <p className="rd-meta" data-verdict-basis="">{lines.basis}</p>
      {lines.after.map((line, at) => <p key={at} className="fw-flag" data-revision-after="">{line}</p>)}
      {view.later_verdicts.map((one) => {
        const record = view.thread.records.find((item) => item.note_id === one.closing_id);
        return record === undefined ? null : <p key={one.closing_id} className="rd-meta" data-later-verdict={one.word}>
          {closingLine(view, record)}</p>;
      })}
    </section>
  );
}

function Records({ view }: { view: RoundView }) {
  const records = view.thread.records;
  return (
    <section className="rd-records" aria-labelledby="rd-records-title">
      <h2 id="rd-records-title">This round's records</h2>
      {records.length === 0 ? <p className="desk-empty" data-records="none">Nothing is saved for this round yet.</p> : (
        <ol className="desk-list" aria-label="Your notes and closings, oldest first">
          {records.map((record) => (
            <li key={record.note_id} data-record={record.note_id}
                data-record-kind={record.record_kind === "closing" ? "closing" : "note"}>
              <div className="desk-owner">
                <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
                <p className="desk-meta" data-record-line="">{recordLine(view, record)}</p>
                {record.record_kind === "closing" && <p className="desk-meta" data-closing-line=""
                  {...(record.verdict === null ? { "data-text-only": "" } : {})}>{closingLine(view, record)}</p>}
                <p className="desk-own desk-words" dir="auto"
                   {...(record.record_kind === "closing" ? { "data-closing-words": "" } : { "data-note-text": "" })}>
                  {record.text}</p>
                {record.record_kind === "release_note" && <>
                  {record.expectation !== null && <p className="desk-line" data-expectation="">Your expectation:{" "}
                    <span className="desk-own" dir="auto">{record.expectation}</span></p>}
                  {record.question !== null && <p className="desk-line" data-question="">Your question:{" "}
                    <span className="desk-own" dir="auto">{record.question}</span></p>}
                  <p className="desk-meta" data-check-by="">Check by {record.check_by}</p>
                  {record.held_before_saved && <p className="desk-withheld">A verified weekly snapshot retrieved before
                    this note was saved holds the week.</p>}
                </>}
              </div>
            </li>))}
        </ol>)}
    </section>
  );
}

function NoteForm({ view, draft, reload, sentSha, onSend }: { view: RoundView; draft: Draft; reload: () => void;
  sentSha: string | null; onSend: (sha: string | null) => void }) {
  const id = view.round_id;
  const offered = canExpect(view);
  const sentExpectation = useRef(false);  // whether the save in flight sent the expectation field
  const save = useSettledSave<RoundNoteBody, RoundSent, RoundRecord>({
    // A refusal may follow from a round that changed since it was read (the window closed, the week held), so any
    // 4xx reads it again, as the hook does itself after a 409 or a 404; the draft lives above the form.
    send: async (body) => {
      const result = await saveRoundNote(id, body);
      if (result.state === "refused" && result.status !== 409 && result.status !== 404) reload();
      return result;
    },
    sentOf: (body) => sentRoundNote(id, body), notSaved: NOT_SAVED, onReload: reload, settle: settleRound, clears,
    onSaved: () => { onSend(null); draft.clear(!sentExpectation.current); reload(); } });
  // Words typed for an expectation the round no longer takes stay on screen, apart, and are never sent; the owner may
  // move them into the note with the labelled button.
  const kept = !offered && serverTrim(draft.expectation) !== "";
  const open = save.phase === "idle" || save.phase === "saved";
  const ready = open && serverTrim(draft.text) !== "";
  const expected = view.round?.expected_at.slice(0, 10) ?? "";
  const change = (set: (value: string) => void) => (event: { target: { value: string } }) => {
    save.edited();
    set(event.target.value);
  };
  // A saved note can never be edited or deleted, so Enter in the date field must not send the form.
  const noImplicitSave = (event: { key: string; preventDefault: () => void }) => {
    if (event.key === "Enter") event.preventDefault();
  };
  const submit = () => {
    if (!ready) return;
    sentExpectation.current = offered;
    // The digest of the read this form rendered, kept until the next save: a refresh between loading and saving
    // gives a 409, the round is read again and the panel is marked; the draft stays above the form.
    const body = roundNoteBody(view, { text: draft.text, question: draft.question, expectation: draft.expectation,
      checkBy: draft.checkBy }, offered);
    onSend(body.evidence_sha256);
    void save.run(body);
  };
  const moveIntoNote = () => {
    save.edited();
    draft.setText(serverTrim(draft.text) === "" ? draft.expectation : `${draft.text}\n${draft.expectation}`);
    draft.setExpectation("");
  };
  return (
    <form className="desk-close rd-form" data-form="note" aria-labelledby="rd-form-title"
          onSubmit={(event) => { event.preventDefault(); submit(); }}>
      <h2 id="rd-form-title">{offered ? "Your expectation, before the release" : "Add a note"}</h2>
      {/* Above every note (the owner's ruling of 10 Dec): the panel the save is bound to is always on screen. */}
      <HeldPanel shown={view.before_entry.shown} part="before" changed={evidenceChanged(sentSha, view)} />
      {offered && <>
        <label className="desk-field">What you expect for this week's distillate stocks, in your own words: a sentence or
          two (optional)
          <textarea dir="auto" rows={3} maxLength={MAX_EXPECTATION} value={draft.expectation} readOnly={!open}
                    data-field="expectation" onChange={change(draft.setExpectation)} /></label>
        <p className="desk-meta">{draft.expectation.length} of {MAX_EXPECTATION} characters</p>
        {view.round !== null && <p className="rd-window" data-window="">Saved once, with this server's time, and only
          while this week is not held here. It cannot be edited: a change before the scheduled time is saved as a new
          entry and listed apart, and the first stays the expectation of record. The window closes at {closeName(view)},
          {" "}{scheduledStamp(view.round.window_close)}. A postponement does not reopen it; after it only a note
          saves.</p>}
      </>}
      {kept && (
        <div className="rd-kept" data-kept-expectation="">
          <p className="desk-meta">This round no longer takes an expectation, so these words are not sent. They are kept
            here, and you may move them into your note:</p>
          <p className="desk-own rd-kept-words" dir="auto" data-kept-words="">{draft.expectation}</p>
          <p className="desk-actions"><button type="button" className="desk-button is-quiet" disabled={!open}
            data-move-kept="" onClick={moveIntoNote}>Move these words into the note</button></p>
        </div>)}
      <label className="desk-field">Your note, in your own words (required){offered
        ? ": what the expectation rests on, or anything you want to keep with it" : ""}
        <textarea dir="auto" rows={3} maxLength={MAX_NOTE} value={draft.text} readOnly={!open} data-field="text"
                  onChange={change(draft.setText)} /></label>
      <p className="desk-meta">{draft.text.length} of {MAX_NOTE} characters</p>
      <label className="desk-field">A question for the check (optional)
        <textarea dir="auto" rows={2} maxLength={MAX_QUESTION} value={draft.question} readOnly={!open}
                  data-field="question" onChange={change(draft.setQuestion)} /></label>
      <label className="desk-field">Check by (optional)
        <input type="date" value={draft.checkBy} min={expected} disabled={!open} data-field="check-by"
               onKeyDown={noImplicitSave} onChange={change(draft.setCheckBy)} /></label>
      <p className="desk-meta">Left empty, it is the day the figure is expected{expected ? `, ${formatDay(expected)}` : ""};
        a later day is allowed, an earlier one is not.</p>
      <p className="desk-actions">
        <button type="submit" className="desk-button" disabled={!ready} data-save="">
          {save.phase === "sending" ? "Saving…" : offered && serverTrim(draft.expectation) !== ""
            ? "Save the expectation and the note" : "Save the note"}</button></p>
      {save.phase === "settling" && <p className="desk-meta" role="status">No confirmed reply: reading the saved round
        notes…</p>}
      {save.phase === "unknown" && (
        <div className="desk-message is-error" role="alert" data-note-unknown="">
          <p><strong>Not confirmed.</strong> {NOT_CONFIRMED} {save.message} Your text is kept.</p>
          <button type="button" className="desk-button" onClick={save.check}>Check again</button>
        </div>)}
      {save.message !== null && save.phase !== "unknown" && <p className="desk-message" role="status"
        data-note-message="">{save.message}</p>}
      {save.phase === "saved" && save.message === null && <p className="desk-message" role="status">Saved.</p>}
    </form>
  );
}

function Steps({ view }: { view: RoundView }) {
  if (view.round === null || !["planned", "open", "expectation_recorded"].includes(view.state)) return null;
  return (
    <section className="rd-steps" aria-labelledby="rd-steps-title">
      <h2 id="rd-steps-title">How this round runs</h2>
      <ol>
        <li>Save the expectation before {scheduledStamp(view.round.window_close)}.</li>
        <li>EIA releases the report. Nothing here fetches it.</li>
        <li>You run the refresh by hand: <code className="desk-command" data-refresh-command="">
          {roundRefreshCommand(seriesOf(view))}</code> {HISTORY_FILE_WHY}</li>
        <li>Come back here: the figure, the change, the five-year range and the times. Then close the round in your own
          words.</li>
      </ol>
    </section>
  );
}

/**
 * One round of the EIA weekly expectation trial (/events/watch/<round id>, spec sections 4 to 8): its state, the
 * owner's expectation of record beside the figure (never compared by the page), the times each under its own label, the
 * figure held now as context, the note form (the expectation field only while the round is open), the records and the
 * closing in the owner's words. One GET reads it; the only writes are the explicit note and closing. It shows no crack
 * or barrel figure: "See it in Fuels" opens the weekly section, where they stay. The last accepted view stays on screen
 * while it is read again, so typed words are never lost to a reload.
 */
export function RoundPage({ id }: { id: string }) {
  const [loaded, reload] = useLoad((signal) => fetchRound(id, signal), `round:${id}`);
  const [shown, setShown] = useState<RoundView | null>(null);
  const [now] = useState(() => new Date());
  const draft = useDraft();
  const [sentSha, setSentSha] = useState<string | null>(null);  // the digest of the last note save tried
  useUnsavedGuard(draft.dirty);
  useEffect(() => { document.title = "Expectation round · Second Order"; }, []);
  useEffect(() => { if (loaded.state === "ready") setShown(loaded.data); }, [loaded]);
  const failed = loaded.state !== "loading" && loaded.state !== "ready" ? loaded.message : null;
  if (shown === null) {
    if (failed === null) return <p className="desk-loading" role="status">Reading the round…</p>;
    return (
      <section className="state-panel" role="alert">
        <p className="kicker">Release</p>
        <h1>{loaded.state === "missing" ? "No round with that id" : "The round could not be read"}</h1>
        <p>{failed}</p>
        <p className="desk-actions"><button type="button" className="desk-button" onClick={reload}>Try again</button>
          <Link to="/" className="desk-button is-quiet">Back to Events</Link></p>
      </section>
    );
  }
  const view = loaded.state === "ready" ? loaded.data : shown;
  const round = view.round;
  const closing = view.thread.records.at(-1);
  const hasFigure = figureCard(view) !== null;
  const latest = view.thread.latest_note_id;
  return (
    <article className="rd-page" data-page="round" data-round={id} data-state={view.state}>
      <p className="rd-back"><Link to="/">‹ Events · My tracking</Link></p>
      {view.synthetic && (
        <div className="fu-synthetic rd-synthetic" data-synthetic="banner" role="note">
          <span className="stamp">Synthetic figures</span><p>{SYNTHETIC}</p>
        </div>)}
      <header className="rd-head">
        <p className="kicker">{roundKicker(view)}</p>
        <h1>{roundTitle(id)}</h1>
        <p className="rd-state">
          <span className="rd-tag" data-tag={view.state}>{STATE_TAG[view.state]}</span>
          {view.postponed && view.state !== "postponed" && <span className="rd-tag is-moved" data-tag="postponed">
            Postponed</span>}
          <span data-state-line="">{stateLine(view, now)}</span>
        </p>
        {view.state === "waiting" && <div className="rd-command" data-refresh-command="">
          <CopyCommand command={roundRefreshCommand(seriesOf(view))} />
          <p className="rd-note">{HISTORY_FILE_WHY}</p></div>}
        {view.missed && <p className="rd-missed" data-missed="">{MISSED}.</p>}
        {view.state === "closed" && closing?.record_kind === "closing" && (
          <div className="desk-owner" data-closed="">
            <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
            <p className="desk-own desk-words" dir="auto" data-closing-words="">{closing.text}</p>
          </div>)}
      </header>
      {failed !== null && <p className="desk-problem" role="alert">The round could not be read again: {failed}{" "}
        <button type="button" className="desk-button" onClick={reload}>Try again</button></p>}
      {view.trial.problem !== null && <p className="desk-problem" role="alert" data-trial="unreadable">
        {view.trial.problem}</p>}
      {view.ledger.state === "invalid" && <p className="desk-problem" role="alert" data-ledger="invalid">
        {view.ledger.problem}</p>}
      <div className="rd-columns">
        <div className="rd-main">
          {(view.expectation_of_record !== null || hasFigure) && (
            <div className="rd-pair">
              <Expectation view={view} />
              <Figure view={view} />
            </div>)}
          {hasFigure && <p className="rd-note" data-side-by-side="">{SIDE_BY_SIDE}</p>}
          <VerdictOfRecord view={view} />
          {canWrite(view) && <NoteForm view={view} draft={draft} reload={reload} sentSha={sentSha}
                                       onSend={setSentSha} />}
        </div>
        <aside className="rd-aside">
          {!hasFigure && !canWrite(view) && (
            <section className="rd-card" aria-labelledby="rd-held-title">
              <h2 id="rd-held-title" className="rd-sr">What is held now</h2>
              <HeldPanel shown={view.before_entry.shown} part="before" changed={evidenceChanged(sentSha, view)} />
              <p className="rd-note">Context only. The weekly table, the barrel and the crack stay on Fuels.</p>
            </section>)}
          <section className="rd-card" aria-labelledby="rd-fuels-title">
            <h2 id="rd-fuels-title">Context in Fuels</h2>
            <p className="rd-note">The weekly section: the 52-week line, gasoline stocks, refinery inputs, and the barrel
              and the crack above it, by their own rules.</p>
            <p className="desk-actions"><Link to="/fuels#weekly" className="desk-button" data-fuels-link="">See it in
              Fuels</Link></p>
          </section>
        </aside>
      </div>
      <LaneTimes view={view} now={now} />
      <Records view={view} />
      {canCloseRound(view) && latest !== null && (
        <section className="rd-close" aria-labelledby="rd-close-title" data-close-block="">
          <h2 id="rd-close-title">Close round {round?.round ?? ""}</h2>
          <p className="desk-note">Closing is separate from writing a note: it records that you are done with this round,
            in your own words. A closing is one more record; a note after it opens the round again.</p>
          <CloseControl about={{ kind: "release", id }} closes={latest} latest={view.ledger.latest} onReload={reload}
                        onClosed={reload} closer={closerOf(id)} verdict={{ words: view.verdict_terms.words,
                          against: view.verdict_terms.against,
                          empty: view.expectation_of_record === null ? "nothing_to_judge" : "text_only" }} />
        </section>)}
      <Steps view={view} />
    </article>
  );
}
