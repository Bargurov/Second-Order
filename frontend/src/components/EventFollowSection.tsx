import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { useLoad } from "../api";
import type { StoredRecord } from "../desk";
import {
  boundUser, eventCloser, eventNoteBody, fetchEventFollowUp, isEventSent, newRequestId, saveEventFollowNote,
  screenOrigin, sentEventNote, settleEventFollowUp, type EventFollowView, type EventNoteBody, type EventOrigin,
  type EventRecord, type EventSent,
} from "../eventFollowUp";
import {
  dropKind, keepingCloser, keepingSends, keepShown, keptLine, LEAVE_WORDS, NOT_OPEN, peekKept, putBack, putKept,
  restoredLine, restorePlan, savedLine, takeKept, unkept, unsentClosing, unsentNote, wasSaved, type Back, type Kind,
  type KeptClosing, type KeptNote, type NoteWords,
} from "../eventFollowDraft";
import {
  basisNote, CHANGED, closedLine, closeHold, followingLine, followOffer, FORM_WORDS, formKind, LATEST_ONLY,
  latestVersion, NOT_FOLLOWING, recordVersionLine, reloadHref, savedOnceLine, todayUtc, type FormKind,
} from "../eventFollowWords";
import { formatUtc } from "../format";
import { MAX_EXPECTATION, MAX_NOTE, MAX_QUESTION } from "../followUp";
import type { ManualEventView } from "../manualEvent";
import { eventHref, tabStorage } from "../manualEventReturn";
import { PERSONAL_MARK } from "../personalMark";
import { Link } from "../router";
import { serverTrim } from "../serverText";
import { CloseControl } from "./CloseFollowUp";
import { useUnsavedCheck } from "./ResearchNotes";
import { useSettledSave } from "./settledSave";
import "../desk.css";

const NOT_SAVED = "Not saved: the saved event follow-ups hold no such note. Your text is kept; you may save it again.";
const NOT_CONFIRMED = "The note may or may not have been saved, and nothing is sent again automatically.";
// The 201 reply has been checked against the bound account and a settled one against the reply's (eventFollowUp.ts);
// here the record is checked once more against the whole request that was sent.
const clears = (outcome: { state: string; record?: unknown }, sent: EventSent) => outcome.state === "saved"
  && isEventSent(outcome.record, sent, null);

/**
 * Close… on a manual event's open thread, on the event page and in My tracking (F1). The closing is bound to `drawn`,
 * the event version of the read that drew the screen (the page's own read; the Desk read's line), taken when Close… is
 * opened (CloseControl's `onOpen`) and kept until the send, whatever is read after it. When a later read draws another
 * version or file than the one taken, nothing is sent: the words stay, and the owner chooses Close… again to close on
 * the version now shown (closeHold); a closing is never moved to it silently. `enabled` false (the page offers no
 * write) holds it with nothing to open again; an idle one is then not shown. Checking a lost reply is always possible.
 * `keep`, on the event page only: a closing not saved keeps its words in this tab (eventFollowDraft.ts); My tracking's
 * keeps nothing. `restored`: kept words put back on this page's load, Close… opened with them on the version drawn.
 * `onWords` hears the words Close… holds and the version they were opened on (the event page's leave-page question
 * and its kept words); nothing is heard as Close… goes.
 */
export function EventCloseControl({ drawn, closes, latest, enabled = true, onReload, onClosed, keep = false,
  restored = null, onWords }: { drawn: EventOrigin; closes: string; latest: string | null; enabled?: boolean;
  onReload: () => void; onClosed: (record: StoredRecord) => void; keep?: boolean; restored?: string | null;
  onWords?: (words: string, origin: EventOrigin) => void }) {
  const [origin, setOrigin] = useState<EventOrigin>(drawn);
  const closer = useMemo(() => {
    const plain = eventCloser(origin.id, origin);
    return keep ? keepingCloser(tabStorage(), plain, boundUser()?.user_id ?? null) : plain;
  }, [origin, keep]);
  return (
    <div className="desk-close-set" data-event-close={`${origin.version}`}>
      <CloseControl about={{ kind: "manual_event", id: drawn.id }} closes={closes} latest={latest} closer={closer}
                    onOpen={() => setOrigin({ id: drawn.id, version: drawn.version, sha256: drawn.sha256 })}
                    hold={closeHold(origin, drawn, enabled)} onReload={onReload} onClosed={onClosed}
                    restored={restored} onWords={onWords && ((words) => onWords(words, origin))} />
    </div>
  );
}

/** The draft lives in the section, above the form, so a reload after a save or a refusal never loses what was typed. */
function useDraft() {
  const [text, setText] = useState("");
  const [question, setQuestion] = useState("");
  const [expectation, setExpectation] = useState("");
  const [checkBy, setCheckBy] = useState("");
  const fill = (words: NoteWords) => {
    setText(words.text);
    setQuestion(words.question);
    setExpectation(words.expectation);
    setCheckBy(words.checkBy);
  };
  const clear = () => fill({ text: "", question: "", expectation: "", checkBy: "" });
  const dirty = [text, question, expectation].some((value) => serverTrim(value) !== "") || checkBy !== "";
  return { text, setText, question, setQuestion, expectation, setExpectation, checkBy, setCheckBy, fill, clear, dirty };
}
type Draft = ReturnType<typeof useDraft>;
type Save = ReturnType<typeof useSettledSave<EventNoteBody, EventSent, EventRecord>>;

/** Every note and closing about the event, oldest first, under the personal mark, each with the version it named. */
function Records({ view }: { view: EventFollowView }) {
  if (view.records.length === 0) return null;
  return (
    <ol className="desk-list me-follow-records" data-records="" aria-label="Your notes and closings, oldest first">
      {view.records.map((record) => {
        const closing = record.record_kind === "closing";
        return (
          <li key={record.note_id} data-record={record.note_id} data-record-kind={closing ? "closing" : "note"}
              data-on-latest={record.on_latest ? "yes" : "no"}>
            <div className="desk-owner">
              <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
              <p className="desk-meta" data-record-line=""><span data-record-version="">
                {recordVersionLine(closing ? "closing" : "note", record.named.version)}</span>
                {" · "}{formatUtc(record.saved_at)} by {record.account.username}</p>
              <p className="desk-own desk-words" dir="auto"
                 {...(closing ? { "data-closing-words": "" } : { "data-note-text": "" })}>{record.text}</p>
              {record.record_kind === "event_follow_note" && <>
                {record.question !== null && <p className="desk-line" data-question="">Your question:{" "}
                  <span className="desk-own" dir="auto">{record.question}</span></p>}
                {record.expectation !== null && <p className="desk-line" data-expectation="">Your expectation:{" "}
                  <span className="desk-own" dir="auto">{record.expectation}</span></p>}
                {record.check_by !== null && <p className="desk-meta" data-check-by="">Check by {record.check_by}</p>}
              </>}
            </div>
          </li>);
      })}
    </ol>
  );
}

/** The thread's state in one line: not followed, followed since, closed, or updated after it was closed. */
function ThreadLine({ view }: { view: EventFollowView }) {
  const thread = view.thread;
  if (thread === null) {
    return view.ledger.state === "valid" ? <p className="me-follow-state" data-thread="none">{NOT_FOLLOWING}</p> : null;
  }
  if (thread.state === "open") {
    return <p className="me-follow-state" data-thread="open" data-following-since="">{followingLine(view)}</p>;
  }
  return <p className="me-follow-state" data-thread="closed"
            {...(thread.line === "updated_after_closing" ? { "data-updated-after-closing": "" } : {})}>
    {closedLine(thread)}</p>;
}

/** Kept words that cannot go back where they would be saved (eventFollowDraft.putBack): shown read-only and
 * selectable, kept in this tab for the next load, after the section's sentence that says why (or NOT_OPEN, given as
 * `why`), with Discard these words. */
function KeptWords({ kind, part, why, onDiscard }: { kind: Kind; part: KeptNote | KeptClosing; why: string | null;
  onDiscard: () => void }) {
  const note = kind === "note" ? (part as KeptNote).words : null;
  const fields = note === null ? [["closing", "Your closing words", part.words.text]]
    : [["text", "Your note", note.text], ["question", "Your question", note.question],
      ["expectation", "Your expectation", note.expectation]];
  return (
    <div className="desk-close" data-kept-words={kind}>
      <p className="desk-withheld" role="status" data-restored-line="">{keptLine(part.version)}</p>
      {why !== null && <p className="desk-withheld" data-kept-why="">{why}</p>}
      {fields.filter(([, , value]) => value !== "").map(([name, label, value]) => (
        <label key={name} className="desk-field">{label}
          <textarea dir="auto" rows={name === "text" || name === "closing" ? 4 : 2} readOnly value={value}
                    data-kept-field={name} /></label>))}
      {note !== null && note.checkBy !== "" && <p className="desk-meta" data-kept-field="check-by">
        Check by {note.checkBy}</p>}
      <p className="desk-actions"><button type="button" className="desk-button is-quiet" data-discard-words=""
        onClick={onDiscard}>Discard these words</button></p>
    </div>
  );
}

/** The note form, as RoundPage's: one send per save, a refusal keeps the words, a lost reply locks the form until it
 * is settled by a read. `origin` is the version taken when the form was opened; `writable` false keeps the words on
 * screen with nothing to send. `restored`: the line of words put back from this tab, with Discard these words. */
function NoteForm({ kind, origin, draft, save, writable, reading, min, field, restored, onSubmit, onCancel,
  onDiscard }: { kind: FormKind; origin: EventOrigin; draft: Draft; save: Save; writable: boolean; reading: boolean;
  min: string; field: RefObject<HTMLTextAreaElement>; restored: string | null; onSubmit: () => void;
  onCancel: () => void; onDiscard: () => void }) {
  const open = save.phase === "idle" || save.phase === "saved";
  const editable = open && writable;
  const ready = editable && !reading && serverTrim(draft.text) !== "";
  const words = FORM_WORDS[kind];
  const change = (set: (value: string) => void) => (event: { target: { value: string } }) => {
    save.edited();
    set(event.target.value);
  };
  // A saved note can never be edited or deleted, so Enter in the date field must not send the form.
  const noImplicitSave = (event: { key: string; preventDefault: () => void }) => {
    if (event.key === "Enter") event.preventDefault();
  };
  return (
    <form className="desk-close me-follow-form" data-form="event-note" data-form-kind={kind}
          aria-labelledby="me-follow-form-title"
          onSubmit={(event) => { event.preventDefault(); if (ready) onSubmit(); }}>
      <h3 id="me-follow-form-title">{words.heading}</h3>
      {restored !== null && <p className="desk-message" role="status" data-restored-line="">{restored}</p>}
      <label className="desk-field">Your note, in your own words (required)
        <textarea ref={field} dir="auto" rows={4} maxLength={MAX_NOTE} value={draft.text} readOnly={!editable}
                  data-field="text" onChange={change(draft.setText)} /></label>
      <p className="desk-meta">{draft.text.length} of {MAX_NOTE} characters</p>
      <label className="desk-field">A question for the next check (optional)
        <textarea dir="auto" rows={2} maxLength={MAX_QUESTION} value={draft.question} readOnly={!editable}
                  data-field="question" onChange={change(draft.setQuestion)} /></label>
      <p className="desk-meta">{draft.question.length} of {MAX_QUESTION} characters</p>
      <label className="desk-field">Your expectation (optional)
        <textarea dir="auto" rows={2} maxLength={MAX_EXPECTATION} value={draft.expectation} readOnly={!editable}
                  data-field="expectation" onChange={change(draft.setExpectation)} /></label>
      <p className="desk-meta">{draft.expectation.length} of {MAX_EXPECTATION} characters</p>
      <label className="desk-field">Check by (optional)
        <input type="date" value={draft.checkBy} min={min} disabled={!editable} data-field="check-by"
               onKeyDown={noImplicitSave} onChange={change(draft.setCheckBy)} /></label>
      <p className="desk-meta" data-saved-once="">{savedOnceLine(origin.version)}</p>
      <p className="desk-actions">
        <button type="submit" className="desk-button" disabled={!ready} data-save="">
          {save.phase === "sending" ? "Saving…" : words.save}</button>
        {editable && <button type="button" className="desk-button is-quiet" data-cancel="" onClick={onCancel}>
          Cancel</button>}
        {editable && restored !== null && <button type="button" className="desk-button is-quiet"
          data-discard-words="" onClick={onDiscard}>Discard these words</button>}
      </p>
      {save.phase === "settling" && <p className="desk-meta" role="status">No confirmed reply: reading the saved event
        follow-ups…</p>}
      {save.phase === "unknown" && (
        <div className="desk-message is-error" role="alert" data-note-unknown="">
          <p><strong>Not confirmed.</strong> {NOT_CONFIRMED} {save.message} Your text is kept.</p>
          <button type="button" className="desk-button" onClick={save.check}>Check again</button>
        </div>)}
      {save.message !== null && save.phase !== "unknown" && <p className="desk-message" role="status"
        data-note-message="">{save.message}</p>}
    </form>
  );
}

/**
 * Your follow-up on a manual event's page (#follow; spec 8): whether the owner follows it, every note and closing with
 * the version it named, and what may be written. A note, Reopen… and Close… are offered only when the page shows the
 * latest version and the follow-up read's event is that very version and file; each takes the page's own read as its
 * origin when it is opened and keeps it until the send (F1). Otherwise the section says why: an earlier version is on
 * screen, the event has another latest version (the server's sentence and Reload), or the ledger or the event cannot be
 * read. `arrival` is what the address asked for: #reopen opens the note form on a closed thread with its note field
 * focused, #follow brings the section into view. `today` is the server's day (the Desk's), when known. One GET reads
 * it; the only writes are the explicit note and closing. The last accepted read stays on screen while it is read again.
 * Words a note or Close… sent here without being saved are kept in this tab, each kind in its own slot with the
 * whole request and the account the page is bound to (eventFollowDraft.ts). Once the first read has answered they are
 * taken back: another account's stay kept and unseen; words whose whole request a record holds, by that account, were
 * saved and are only named; the others go into the note form or Close… on the version now on screen (its origin is
 * this page's, F1), or are shown read-only and kept while this page cannot save them. Close…'s words, sent or not, are
 * kept and shown the same way when a read shows the thread no longer open; the note form's are kept when Reload is
 * chosen. Leaving the page asks for any words on screen, the note's or Close…'s, that are not the kept ones, decided as
 * it is left.
 */
export function EventFollowSection({ page, today, arrival }: { page: ManualEventView; today: string | null;
  arrival: "reopen" | "follow" | null }) {
  const id = page.id;
  const bound = boundUser()?.user_id ?? null;
  const [loaded, reload] = useLoad((signal) => fetchEventFollowUp(id, signal), `event-follow:${id}`);
  const [shown, setShown] = useState<EventFollowView | null>(null);
  const [form, setForm] = useState<{ origin: EventOrigin } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [focusNote, setFocusNote] = useState(false);
  // Kept words taken on this load, by kind: `put` when they went back where they can be saved, else shown and kept.
  // `closeRun` remounts Close…; `closeWords` is what Close… last said it holds, and the version it was opened on: Close…
  // going does not blank it, only "saved" and Discard these words do.
  const [restored, setRestored] = useState<{ note: Back<KeptNote>; closing: Back<KeptClosing> }>(
    { note: null, closing: null });
  const [closeRun, setCloseRun] = useState(0);
  const closeWords = useRef<{ words: string; origin: EventOrigin }>({ words: "", origin: screenOrigin(page) });
  const section = useRef<HTMLElement>(null);
  const noteField = useRef<HTMLTextAreaElement>(null);
  const arrived = useRef(false);
  const took = useRef(false);
  const draft = useDraft();
  useUnsavedCheck(() => unkept(peekKept(tabStorage(), id), {
    note: draft.dirty ? draft : restored.note?.put === false ? restored.note.part.words : null,
    closing: closeWords.current.words !== "" ? closeWords.current.words
      : restored.closing?.put === false ? restored.closing.part.words.text : null }), LEAVE_WORDS);
  useEffect(() => { if (loaded.state === "ready") setShown(loaded.data); }, [loaded]);
  const sends = keepingSends(tabStorage(), { send: (body: EventNoteBody) => saveEventFollowNote(id, body),
    sentOf: (body) => sentEventNote(id, body), settle: settleEventFollowUp, clears }, bound);
  const save = useSettledSave<EventNoteBody, EventSent, EventRecord>({
    send: sends.send, sentOf: (body) => sentEventNote(id, body), notSaved: NOT_SAVED, onReload: reload,
    settle: sends.settle, clears, onSaved: () => {
      draft.clear();
      setForm(null);
      setRestored((now) => ({ ...now, note: null }));
      setNotice("Saved.");
      reload();
    } });
  // The form takes the screen's origin, the page's own read, when it opens (F1).
  const openForm = () => {
    save.setMessage(null);
    setNotice(null);
    setForm({ origin: screenOrigin(page) });
    setFocusNote(true);
  };
  // The address's arrival, once, when the first read has answered.
  useEffect(() => {
    if (arrival === null || arrived.current || loaded.state === "loading") return;
    arrived.current = true;
    const first = loaded.state === "ready" ? loaded.data : null;
    if (arrival === "reopen" && first?.thread?.state === "closed" && followOffer(first, page) === "write") {
      setForm({ origin: screenOrigin(page) });
      setFocusNote(true);
    } else section.current?.scrollIntoView({ block: "start" });
  }, [loaded, arrival, page]);
  // Kept words, taken once the first read has answered (restorePlan): another account's are kept and never shown; words
  // a record holds as their whole request, by that account, were saved and are only named; a note goes into its form, a
  // closing into Close… on an open thread, each on this page's version, and nothing is sent until the owner chooses to;
  // what cannot go back is shown and kept.
  useEffect(() => {
    if (took.current || loaded.state !== "ready") return;
    took.current = true;
    const kept = takeKept(tabStorage(), id);
    if (kept === null) return;
    const view = loaded.data;
    const plan = restorePlan(kept, view.records, bound, followOffer(view, page) === "write",
      view.thread?.state === "open");
    if (plan.keep !== null) putKept(tabStorage(), plan.keep);
    if (plan.saved.length > 0) setNotice(savedLine(plan.saved));
    setRestored({ note: plan.note, closing: plan.closing });
    if (plan.closing?.put) setCloseRun((run) => run + 1);
    if (plan.note?.put) {
      draft.fill(plan.note.part.words);
      setForm({ origin: screenOrigin(page) });
      setFocusNote(true);
    } else if (plan.note !== null || plan.closing !== null) section.current?.scrollIntoView({ block: "start" });
  }, [loaded, id, page, bound]);  // Once (took); the draft's setters do not change.
  // Close…'s words when a read shows the thread no longer open (closed in another tab, a closing refused, a ledger that
  // cannot be verified): Close… is gone, so its words are kept in the tab, as never sent unless a refused send kept these
  // very words, and shown read-only until Discard or until they can go back into Close…. Words a record holds as their
  // whole request were saved, and are only named.
  useEffect(() => {
    const now = loaded.state === "ready" ? loaded.data : null;
    const { words, origin } = closeWords.current;
    if (now === null || now.thread?.state === "open" || serverTrim(words) === "" || restored.closing?.put === false) {
      return;
    }
    const part = keepShown(tabStorage(), id, "closing", unsentClosing(bound, origin, words),
      restored.closing?.part ?? null);
    if (wasSaved(part, now.records)) {
      dropKind(tabStorage(), id, "closing");
      closeWords.current = { words: "", origin };
      setNotice(savedLine(["closing"]));
      setRestored((was) => ({ ...was, closing: null }));
    } else setRestored((was) => ({ ...was, closing: { part, put: false } }));
  }, [loaded, restored, id, bound]);
  // A closing shown because its thread was closed goes into Close… once a read shows the thread open (a note reopened
  // it), taken from the tab as it goes.
  useEffect(() => {
    const now = loaded.state === "ready" ? loaded.data : null;
    if (now === null || restored.closing?.put !== false) return;
    if (!putBack("closing", followOffer(now, page) === "write", now.thread?.state === "open")) return;
    dropKind(tabStorage(), id, "closing");
    setRestored((was) => ({ ...was, closing: was.closing && { ...was.closing, put: true } }));
    setCloseRun((run) => run + 1);
  }, [loaded, restored, id, page]);
  // Discard these words: that kind's kept words are dropped and the form or Close… they went back into is emptied.
  const discard = (kind: Kind) => {
    dropKind(tabStorage(), id, kind);
    if (kind === "note" && restored.note?.put) {
      draft.clear();
      setForm(null);
      save.setMessage(null);
    }
    if (kind === "closing") {
      closeWords.current = { words: "", origin: closeWords.current.origin };
      if (restored.closing?.put) setCloseRun((run) => run + 1);
    }
    setRestored((now) => ({ ...now, [kind]: null }));
  };
  // Reload (the version on screen is no longer the latest): the note form's words on screen, which cannot be sent here,
  // are kept first, so the reload asks nothing and puts them back on the version it shows.
  const keepForReload = () => {
    if (form === null || !draft.dirty) return;
    keepShown(tabStorage(), id, "note", unsentNote(bound, form.origin, draft), restored.note?.part ?? null);
  };
  useEffect(() => {
    const field = noteField.current;
    if (!focusNote || field === null) return;
    setFocusNote(false);
    field.scrollIntoView({ block: "center" });
    field.focus({ preventScroll: true });
  }, [focusNote, form]);

  const failed = loaded.state !== "loading" && loaded.state !== "ready" ? loaded.message : null;
  const view = loaded.state === "ready" ? loaded.data : shown;
  const head = <h2 id="me-follow-title">Your follow-up</h2>;
  if (view === null) {
    return (
      <section id="follow" ref={section} className="me-block me-follow" data-section="follow"
               aria-labelledby="me-follow-title" data-follow-state={failed === null ? "loading" : "error"}>
        {head}
        {failed === null ? <p className="me-empty" role="status">Reading your follow-up…</p> : (
          <div role="alert">
            <p className="desk-problem">Your follow-up could not be read: {failed}</p>
            <p className="desk-actions">
              <button type="button" className="desk-button" onClick={reload}>Try again</button></p>
          </div>)}
      </section>
    );
  }
  const offer = followOffer(view, page);
  const writable = offer === "write";
  const thread = view.thread;
  const kind = formKind(view);
  const reading = loaded.state === "loading";
  // A form holding words, a refusal or an unsettled save stays on screen whatever the next read offers.
  const kept = draft.dirty || save.phase !== "idle" || save.message !== null;
  const showForm = form !== null && (writable || kept);
  // A closing put back into Close… (only ever on an open thread of a page that can write).
  const restoredClosing = restored.closing?.put && thread?.state === "open" ? restored.closing.part : null;
  const submit = () => {
    if (form === null) return;
    void save.run(eventNoteBody(form.origin, view.ledger.latest, { text: draft.text, question: draft.question,
      expectation: draft.expectation, checkBy: draft.checkBy, follows: thread?.latest_note_id ?? null },
    newRequestId()));
  };
  const opener = thread === null ? { key: "follow", label: "Follow…" }
    : thread.state === "open" ? { key: "add", label: "Add a note…" }
      : thread.line === "updated_after_closing" ? { key: "reopen", label: "Reopen…" }
        : { key: "add", label: "Add a note…" };
  return (
    <section id="follow" ref={section} className="me-block me-follow" data-section="follow"
             aria-labelledby="me-follow-title" data-follow-state="ready" data-offer={offer}
             data-thread-state={thread?.state ?? "none"}>
      {head}
      {failed !== null && <p className="desk-problem" role="alert">Your follow-up could not be read again: {failed}{" "}
        <button type="button" className="desk-button" onClick={reload}>Try again</button></p>}
      {view.ledger.state === "invalid" && <p className="desk-problem" role="alert" data-ledger="invalid">
        {view.ledger.problem}</p>}
      {view.event === null && <p className="desk-problem" role="alert" data-event-problem="">{view.event_problem}</p>}
      <ThreadLine view={view} />
      <Records view={view} />
      {thread !== null && basisNote(thread) !== null && <p className="desk-line" data-basis-line="">
        {basisNote(thread)}</p>}
      {offer === "older" && <>
        <p className="me-note" data-latest-only="">{LATEST_ONLY}</p>
        <p className="me-follow-link"><Link to={eventHref(id, null)} data-open-latest="">
          Open version {latestVersion(view, page)}</Link></p>
      </>}
      {offer === "changed" && <>
        <p className="desk-withheld" role="status" data-changed="">{CHANGED}</p>
        <p className="me-follow-link"><a href={reloadHref(window.location)} data-reload=""
          onClick={keepForReload}>Reload</a></p>
      </>}
      {notice !== null && <p className="desk-message" role="status" data-note-saved="">{notice}</p>}
      {restored.note?.put === false && <KeptWords kind="note" part={restored.note.part} why={null}
        onDiscard={() => discard("note")} />}
      {restored.closing?.put === false && <KeptWords kind="closing" part={restored.closing.part}
        why={writable ? NOT_OPEN : null} onDiscard={() => discard("closing")} />}
      {showForm ? (
        <NoteForm kind={kind} origin={form.origin} draft={draft} save={save} writable={writable} reading={reading}
                  min={today ?? todayUtc(new Date())} field={noteField} onSubmit={submit}
                  restored={restored.note?.put ? restoredLine("note", restored.note.part.version) : null}
                  onCancel={() => { setForm(null); save.setMessage(null); }} onDiscard={() => discard("note")} />)
        : writable && <p className="desk-actions"><button type="button" className="desk-button"
            data-open-form={opener.key} onClick={openForm}>{opener.label}</button></p>}
      {restoredClosing !== null && <div data-restored-closing="">
        <p className="desk-message" role="status" data-restored-line="">
          {restoredLine("closing", restoredClosing.version)}</p>
        <p className="desk-actions"><button type="button" className="desk-button is-quiet" data-discard-words=""
          onClick={() => discard("closing")}>Discard these words</button></p></div>}
      {thread?.state === "open" && (
        <EventCloseControl key={closeRun} drawn={screenOrigin(page)} closes={thread.latest_note_id}
                           latest={view.ledger.latest} enabled={writable} onReload={reload} keep
                           restored={restoredClosing?.words.text ?? null}
                           onWords={(words, origin) => { closeWords.current = { words, origin }; }}
                           onClosed={() => {
                             setNotice(null);
                             setRestored((now) => ({ ...now, closing: null }));
                             reload();
                           }} />)}
    </section>
  );
}
