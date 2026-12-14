import { useEffect, useRef, useState } from "react";
import { useLoad } from "../api";
import { dueLabel } from "../desk";
import {
  canClose, differsLine, fetchFollowUp, followsOf, MAX_EXPECTATION, MAX_NOTE, MAX_QUESTION, noteBody, saveEventNote,
  notHeldFacts, notHeldWhy, savedOnLine, seenBy, sentNote, versionNote, type ClosingRecord, type Current,
  type FollowUpView, type NoteBody, type NoteRecord,
  type Seen,
} from "../followUp";
import { formatUtc } from "../format";
import { officialLink } from "../inbox";
import { PERSONAL_MARK } from "../personalMark";
import { serverTrim } from "../serverText";
import { CloseControl } from "./CloseFollowUp";
import { useUnsavedGuard } from "./ResearchNotes";
import { useSettledSave } from "./settledSave";
import "../desk.css";

const NOT_SAVED = "Not saved: the saved follow-ups hold no such note. Your text is kept; you may save it again.";
const NOT_CONFIRMED = "The note may or may not have been saved, and nothing is sent again automatically.";
const NOT_HELD = "This machine does not hold this entry, so a note cannot be written about it.";

function EntryLink({ link }: { link: string }) {
  return officialLink(link) ? <a href={link} target="_blank" rel="noreferrer">{link}</a> : <code>{link}</code>;
}

/** The entry as it is now, or as a note saw it: its title, excerpt, link and the feed's own timestamp. */
function EntryFacts({ facts }: { facts: Seen | Current }) {
  const stamp = "timestamp" in facts ? facts.timestamp : facts.feed_timestamp_raw;
  return (
    <div className="fu-facts">
      <p className="desk-title" dir="auto">{facts.title || "An entry without a title"}</p>
      {facts.excerpt !== null && facts.excerpt !== "" && <p className="desk-line" dir="auto">{facts.excerpt}</p>}
      <p className="desk-meta"><EntryLink link={facts.link} /></p>
      <p className="desk-meta">Feed timestamp: <code>{stamp ?? "none"}</code>. Not a verified release time.</p>
    </div>
  );
}

function VersionOnScreen({ view }: { view: FollowUpView }) {
  const current = view.current;
  if (current === null) {
    return (
      <>
        <p className="desk-withheld" data-held="no">{NOT_HELD}</p>
        <p className="desk-meta" data-not-held-why={view.archive.state}>{notHeldWhy(view)}</p>
      </>
    );
  }
  const unnumbered = versionNote(view);
  return (
    <div className="fu-screen" data-version-on-screen={current.content_sha256}>
      <p className="desk-label">The version on screen{current.version === null ? ""
        : ` (version ${current.version} of ${current.versions})`}</p>
      {unnumbered !== null && <p className="desk-meta" data-version-note={view.archive.state}>{unnumbered}</p>}
      <EntryFacts facts={current} />
    </div>
  );
}

function NoteItem({ view, note }: { view: FollowUpView; note: NoteRecord }) {
  const differs = differsLine(note);
  const then = seenBy(view, note);
  const notHeld = notHeldFacts(view, note);
  return (
    <li data-record={note.note_id} data-record-kind="note" data-on-latest={note.on_latest ? "yes" : "no"}>
      <div className="desk-owner">
        <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
        <p className="desk-meta">Note saved {formatUtc(note.saved_at)} by {note.account.username} ·{" "}
          {savedOnLine(note)}</p>
        {!note.on_latest && view.current !== null && (
          <div className="fu-earlier" data-earlier-version="">
            <p className="desk-line"><strong>Saved on an earlier version of this entry.</strong>{" "}
              <span data-differs="">{differs}</span></p>
            <div className="fu-compare">
              <div data-what-you-saw=""><p className="desk-label">What you saw</p><EntryFacts facts={then} /></div>
              <div data-now=""><p className="desk-label">Now</p><EntryFacts facts={view.current} /></div>
            </div>
            {notHeld !== null && <p className="desk-meta" data-not-held="">{notHeld.sentence}</p>}
          </div>)}
        {notHeld !== null && view.current === null && (
          <div className="fu-earlier" data-earlier-version="" data-version-not-held="">
            <p className="desk-label">What you saw</p>
            <EntryFacts facts={notHeld.facts} />
            <p className="desk-meta" data-not-held="">{notHeld.sentence}</p>
          </div>)}
        <p className="desk-own desk-words" dir="auto" data-note-text="">{note.text}</p>
        {note.question !== null && <p className="desk-line" data-question="">Your question:{" "}
          <span className="desk-own" dir="auto">{note.question}</span></p>}
        {note.expectation !== null && <p className="desk-line" data-expectation="">Your expectation:{" "}
          <span className="desk-own" dir="auto">{note.expectation}</span></p>}
        {note.check_by !== null && <p className="desk-meta" data-check-by="">Check by {note.check_by}</p>}
        {note.follows !== null && <p className="desk-meta" data-follows="">This note follows your earlier note.</p>}
      </div>
    </li>
  );
}

function ClosingItem({ closing }: { closing: ClosingRecord }) {
  return (
    <li data-record={closing.note_id} data-record-kind="closing">
      <div className="desk-owner">
        <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
        <p className="desk-meta" data-closed-at="">Closed {formatUtc(closing.saved_at)} by {closing.account.username}</p>
        <p className="desk-own desk-words" dir="auto" data-closing-words="">{closing.text}</p>
      </div>
    </li>
  );
}

function ThreadState({ view }: { view: FollowUpView }) {
  const thread = view.thread;
  if (thread === null) return <p className="desk-empty" data-thread="none">No note has been saved about this entry.</p>;
  if (thread.state === "closed") {
    return <p className="desk-line" data-thread="closed">This follow-up was closed{thread.closed === null ? ""
      : ` ${formatUtc(thread.closed.saved_at)}`}. A note saved now opens it again.</p>;
  }
  return (
    <div data-thread="open">
      <p className="desk-due" data-due-label={thread.due}>{dueLabel(thread)}</p>
      <p className="desk-line">This follow-up is open until you close it.</p>
    </div>
  );
}

/** The form's own state lives above it, so a reload after a save or a refusal never loses what was typed. */
function useDraft() {
  const [text, setText] = useState("");
  const [question, setQuestion] = useState("");
  const [expectation, setExpectation] = useState("");
  const [checkBy, setCheckBy] = useState("");
  const clear = () => { setText(""); setQuestion(""); setExpectation(""); setCheckBy(""); };
  const dirty = serverTrim(text) !== "" || serverTrim(question) !== "" || serverTrim(expectation) !== "" || checkBy !== "";
  return { text, setText, question, setQuestion, expectation, setExpectation, checkBy, setCheckBy, clear, dirty };
}

/**
 * The follow-up block of an Inbox entry's event page (spec 5.1 to 5.5): the version on screen, every note and closing
 * oldest first, the note form and, while the thread is open, a separate closing. A note is bound to the version on
 * screen and sent once; a lost reply locks the form and is settled from the saved records, never by sending again.
 * The last accepted view stays on screen while it is read again, so typed words are never lost to a reload.
 */
export function EventFollowUp({ itemId }: { itemId: string }) {
  const [loaded, reload] = useLoad((signal) => fetchFollowUp(itemId, signal), `follow-up:${itemId}`);
  const [shown, setShown] = useState<FollowUpView | null>(null);
  const draft = useDraft();
  const scrolled = useRef(false);
  const reading = loaded.state === "loading";
  useUnsavedGuard(draft.dirty);
  useEffect(() => { if (loaded.state === "ready") setShown(loaded.data); }, [loaded]);
  // An address ending in #follow-up brings this block into view once, when it has loaded.
  useEffect(() => {
    if (loaded.state === "loading" || scrolled.current) return;
    scrolled.current = true;
    if (window.location.hash === "#follow-up") document.getElementById("follow-up")?.scrollIntoView();
  }, [loaded.state]);
  const save = useSettledSave<NoteBody>({ send: (body) => saveEventNote(itemId, body),
    sentOf: (body) => sentNote(itemId, body), notSaved: NOT_SAVED, onReload: reload,
    onSaved: () => { draft.clear(); reload(); } });
  const failed = loaded.state !== "loading" && loaded.state !== "ready" ? loaded.message : null;

  if (shown === null) {
    if (failed === null) return <p className="desk-loading" role="status">Reading your follow-up…</p>;
    return (
      <div role="alert">
        <p className="desk-problem">Your follow-up could not be read: {failed}</p>
        <button type="button" className="desk-button" onClick={reload}>Try again</button>
      </div>
    );
  }
  const view = loaded.state === "ready" ? loaded.data : shown;
  const valid = view.ledger.state === "valid";
  const writable = valid && view.current !== null;
  const open = save.phase === "idle" || save.phase === "saved";
  const keep = draft.dirty || save.phase !== "idle";
  const ready = open && writable && !reading && serverTrim(draft.text) !== "";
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
    void save.run(noteBody(view, { text: draft.text, question: draft.question, expectation: draft.expectation,
      checkBy: draft.checkBy, follows: followsOf(view) }));
  };
  return (
    <div className="fu-block" data-follow-up-block={itemId}>
      <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
      {failed !== null && <p className="desk-problem" role="alert">Your follow-up could not be read again: {failed}{" "}
        <button type="button" className="desk-button" onClick={reload}>Try again</button></p>}
      {!valid && <p className="desk-problem" role="alert" data-ledger="invalid">{view.ledger.problem}</p>}
      <VersionOnScreen view={view} />
      <ThreadState view={view} />
      {view.records.length > 0 && (
        <ol className="desk-list fu-records" aria-label="Your notes and closings, oldest first">
          {view.records.map((record) => record.record_kind === "event_note"
            ? <NoteItem key={record.note_id} view={view} note={record} />
            : <ClosingItem key={record.note_id} closing={record} />)}
        </ol>)}
      {(writable || keep) && (
        <form className="desk-close fu-form" data-form="note"
              onSubmit={(event) => { event.preventDefault(); submit(); }}>
          <h3>Write a note</h3>
          {followsOf(view) !== null && <p className="desk-meta" data-follows-note="">This note follows your earlier
            note.</p>}
          <label className="desk-field">Your note, in your own words (required)
            <textarea dir="auto" rows={4} maxLength={MAX_NOTE} value={draft.text} readOnly={!open} data-field="text"
                      onChange={change(draft.setText)} /></label>
          <p className="desk-meta">{draft.text.length} of {MAX_NOTE} characters</p>
          <label className="desk-field">A question for the next check (optional)
            <textarea dir="auto" rows={2} maxLength={MAX_QUESTION} value={draft.question} readOnly={!open}
                      data-field="question" onChange={change(draft.setQuestion)} /></label>
          <p className="desk-meta">{draft.question.length} of {MAX_QUESTION} characters</p>
          <label className="desk-field">An expectation, in your own words (optional)
            <textarea dir="auto" rows={2} maxLength={MAX_EXPECTATION} value={draft.expectation} readOnly={!open}
                      data-field="expectation" onChange={change(draft.setExpectation)} /></label>
          <p className="desk-meta">{draft.expectation.length} of {MAX_EXPECTATION} characters</p>
          <label className="desk-field">Check by (optional)
            <input type="date" value={draft.checkBy} disabled={!open} data-field="check-by" onKeyDown={noImplicitSave}
                   onChange={change(draft.setCheckBy)} /></label>
          <p className="desk-meta">The note is saved on the version shown above and is never edited afterwards.</p>
          <p className="desk-actions">
            <button type="submit" className="desk-button" disabled={!ready}>
              {save.phase === "sending" ? "Saving…" : "Save note"}</button></p>
          {!writable && <p className="desk-withheld" data-forms="closed">{valid ? NOT_HELD
            : "Nothing can be saved while the saved follow-ups cannot be verified."}</p>}
          {save.phase === "settling" && <p className="desk-meta" role="status">No confirmed reply: reading the saved
            follow-ups…</p>}
          {save.phase === "unknown" && (
            <div className="desk-message is-error" role="alert" data-note-unknown="">
              <p><strong>Not confirmed.</strong> {NOT_CONFIRMED} {save.message} Your text is kept.</p>
              <button type="button" className="desk-button" onClick={save.check}>Check again</button>
            </div>)}
          {save.message !== null && save.phase !== "unknown" && <p className="desk-message" role="status"
            data-note-message="">{save.message}</p>}
          {save.phase === "saved" && save.message === null && <p className="desk-message" role="status">Saved.</p>}
        </form>)}
      {canClose(view) && view.thread !== null && (
        <div className="fu-close" data-close-block="">
          <h3>Close this follow-up</h3>
          <p className="desk-note">Closing is separate from writing a note: it records that you are done with this
            entry, in your own words.</p>
          <CloseControl about={view.thread.about} closes={view.thread.latest_note_id} latest={view.ledger.latest}
                        onReload={reload} onClosed={reload} />
        </div>)}
    </div>
  );
}
