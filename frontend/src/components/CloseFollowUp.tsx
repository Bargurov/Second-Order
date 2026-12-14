import { useEffect, useRef, useState } from "react";
import { closeFollowUp, MAX_CLOSING, type About, type ClosingBody, type SaveResult, type Sent, type StoredRecord } from "../desk";
import { closingWithVerdict, type Against, type VerdictWord } from "../round";
import {
  CONFIRM_TEXT_ONLY, confirmVerdict, NO_OBSERVATION, NOTHING_TO_JUDGE, VERDICT_LEGEND, VERDICT_NULL_HINT, VERDICT_TEXT,
} from "../roundText";
import { useSettledSave, type SettleOutcome } from "./settledSave";
import { serverTrim } from "../serverText";
import "../desk.css";

const NOT_SAVED = "Not saved: the saved follow-ups hold no such closing. Your words are kept; you may close it again.";
const NOT_CONFIRMED = "The closing may or may not have been saved, and nothing is sent again automatically.";
const sentOf = (body: ClosingBody): Sent => ({ parent_note_id: body.parent_note_id, record_kind: "closing",
  about: body.about, text: body.text, closes: body.closes });

/** Another ledger's closing (the expectation trial's rounds): its one POST, the record it is looked for as, its settling
 * read (a GET), its rule that a record is the whole request, and its words. Without one the closing is a follow-up's. */
export type Closer = { send: (body: ClosingBody) => Promise<SaveResult>; sentOf: (body: ClosingBody) => unknown;
  settle: (sent: unknown) => Promise<SettleOutcome<unknown>>;
  clears: (outcome: SaveResult | SettleOutcome<unknown>, sent: unknown) => boolean;
  noun: string; records: string; notSaved: string };
/** A round's verdict choice (spec 5.6): the words the read allows now and the observation they judge; with none, the
 * line that says why the closing carries the owner's words only. */
export type VerdictChoice = { words: VerdictWord[]; against: Against | null; empty: "nothing_to_judge" | "text_only" };

/**
 * Close… on a follow-up (spec 5.5), on the Desk's row and on the event page, and on a round of the expectation trial
 * (`closer`): the owner's closing words and a confirmation, then one POST. A refusal keeps the words (a 409 or 404
 * reloads the page's records); a lost reply locks the form and is settled once from the record that follows the sent
 * parent, with Check again while that cannot be told. An error that is not a refusal ends there too. Nothing here sends
 * the closing a second time.
 *
 * Two optional props serve a closing bound to what the screen showed (a manual event's, F1); without them nothing
 * changes. `onOpen` is called as Close… opens, and as Close… again opens a held one: the caller takes its origin there.
 * `hold`, while set, lets nothing be sent: the words stay on screen, read-only, with `hold.why`, and Close… again when
 * `hold.again` (Cancel otherwise; an idle held control without `again` is not shown). Check again, a read, is always
 * offered while a lost reply is unsettled. `restored`, words a send did not save that the event page put back
 * (eventFollowDraft.ts): Close… starts open with them, its origin already the caller's; nothing is sent until confirmed.
 * `onWords` hears the words this control holds ("" once closed), for the event page's leave-page question and its kept
 * words. Nothing is said as the control goes: the last words heard are the ones it held when a read removed it.
 *
 * `verdict`, a round's only: with words, a radio group of exactly those words (the EIA-null hint when Can't judge is
 * alone), Close this round… disabled until one is chosen, a confirmation naming it, and the verdict in the body; with
 * none, the line that says why and a closing with the owner's words only (`verdict: null`). A read with new terms clears
 * a chosen word they no longer list, and keeps the words. Without it nothing changes.
 */
export function CloseControl({ about, closes, latest, onReload, onClosed, closer, onOpen, hold, restored = null,
  onWords, verdict = null }: { about: About; closes: string; latest: string | null; onReload: () => void;
  onClosed: (record: StoredRecord) => void; closer?: Closer; onOpen?: () => void;
  hold?: { why: string | null; again: boolean } | null; restored?: string | null;
  onWords?: (words: string) => void; verdict?: VerdictChoice | null }) {
  // idle: only Close… is shown. writing: the words may be edited. confirming: the owner confirms the words.
  const [step, setStep] = useState<"idle" | "writing" | "confirming">(restored === null ? "idle" : "writing");
  const [words, setWords] = useState(restored ?? "");
  const [word, setWord] = useState<VerdictWord | null>(null);
  const allowed = verdict?.words.join(" ") ?? "";
  // A read with new terms: a word they no longer list is cleared; the owner's words stay.
  useEffect(() => { setWord((chosen) => (chosen !== null && !allowed.split(" ").includes(chosen) ? null : chosen)); },
    [allowed]);
  const choosing = verdict !== null && verdict.words.length > 0;
  const chosen = !choosing || word !== null;
  const noun = closer?.noun ?? "follow-up";
  const save = useSettledSave<ClosingBody, unknown, unknown>({ send: closer?.send ?? closeFollowUp,
    sentOf: closer?.sentOf ?? sentOf, notSaved: closer?.notSaved ?? NOT_SAVED, onReload,
    onSaved: (record) => onClosed(record as StoredRecord), settle: closer?.settle, clears: closer?.clears });
  const { phase, message } = save;
  const report = useRef(onWords);
  report.current = onWords;
  useEffect(() => { report.current?.(phase === "saved" ? "" : words); }, [words, phase]);
  const writing = phase === "idle" && step !== "idle";
  const held = hold !== undefined && hold !== null;
  const editing = writing && step === "writing" && !held;

  async function send() {
    if (held) return;
    const body: ClosingBody = { parent_note_id: latest, about, closes, text: serverTrim(words) };
    const saved = await save.run(verdict === null ? body
      : closingWithVerdict(body, choosing ? word : null, { words: verdict.words, against: verdict.against }));
    if (!saved) setStep("writing");
  }
  const open = () => {
    onOpen?.();
    setStep("writing");
  };

  if (phase === "saved") return <p className="desk-message" role="status">Closed.</p>;
  if (phase === "idle" && step === "idle") {
    if (held && !hold.again) return null;
    return <p className="desk-actions"><button type="button" className="desk-button" data-close=""
      onClick={open}>Close…</button></p>;
  }
  return (
    <form className="desk-close" data-close-form="" onSubmit={(event) => {
      event.preventDefault();
      if (editing && serverTrim(words) !== "" && chosen) setStep("confirming");
    }}>
      <label className="desk-field">Your closing words, in your own words (required)
        <textarea dir="auto" rows={3} maxLength={MAX_CLOSING} value={words} readOnly={!editing}
                  data-field="closing" onChange={(event) => {
          setWords(event.target.value);
          save.setMessage(null);
        }} /></label>
      <p className="desk-meta">{words.length} of {MAX_CLOSING} characters. A closing is saved as a new record and is
        never edited or deleted; a note saved later opens the {noun} again.</p>
      {verdict !== null && (choosing ? (
        <fieldset className="rd-verdict" data-verdict-words="">
          <legend>{VERDICT_LEGEND}</legend>
          {verdict.words.length === 1 && verdict.words[0] === "cant_judge" && <p className="desk-meta"
            data-verdict-hint="">{VERDICT_NULL_HINT}</p>}
          {verdict.words.map((one) => (
            <label key={one} className="rd-verdict-word" data-verdict-word={one}>
              <input type="radio" name={`verdict-${closes}`} value={one} checked={word === one}
                     disabled={!editing} onChange={() => { setWord(one); save.setMessage(null); }} />
              {VERDICT_TEXT[one]}</label>))}
        </fieldset>)
        : <p className="desk-meta" {...(verdict.empty === "nothing_to_judge" ? { "data-no-verdict": "" }
          : { "data-text-only": "" })}>{verdict.empty === "nothing_to_judge" ? NOTHING_TO_JUDGE : NO_OBSERVATION}</p>)}
      {editing && (
        <p className="desk-actions">
          <button type="submit" className="desk-button" disabled={serverTrim(words) === "" || !chosen}>
            Close this {noun}…</button>
          <button type="button" className="desk-button is-quiet"
                  onClick={() => { setStep("idle"); save.setMessage(null); }}>Cancel</button>
        </p>)}
      {writing && held && (
        <div data-close-held="">
          {hold.why !== null && <p className="desk-withheld" data-close-held-why="">{hold.why}</p>}
          <p className="desk-actions">
            {hold.again && <button type="button" className="desk-button" data-close-again=""
                                   onClick={() => { save.setMessage(null); open(); }}>Close… again</button>}
            <button type="button" className="desk-button is-quiet"
                    onClick={() => { setStep("idle"); save.setMessage(null); }}>Cancel</button>
          </p>
        </div>)}
      {writing && step === "confirming" && !held && (
        <div className="desk-confirm" role="group" aria-label="Confirm the closing">
          <p>{verdict === null ? `Close this ${noun} with these words?`
            : choosing && word !== null ? confirmVerdict(word) : CONFIRM_TEXT_ONLY}</p>
          <p className="desk-actions">
            <button type="button" className="desk-button" data-confirm-close="" onClick={() => { void send(); }}>
              Yes, close it</button>
            <button type="button" className="desk-button is-quiet" onClick={() => setStep("writing")}>
              Back to the words</button>
          </p>
        </div>)}
      {phase === "sending" && <p className="desk-meta" role="status">Saving the closing…</p>}
      {phase === "settling" && <p className="desk-meta" role="status">No confirmed reply: reading the saved{" "}
        {closer?.records ?? "follow-ups"}…</p>}
      {phase === "unknown" && (
        <div className="desk-message is-error" role="alert">
          <p><strong>Not confirmed.</strong> {NOT_CONFIRMED} {message}</p>
          <button type="button" className="desk-button" onClick={() => { setStep("writing"); save.check(); }}>
            Check again</button>
        </div>)}
      {message !== null && phase !== "unknown" && <p className="desk-message" role="status">{message}</p>}
    </form>
  );
}
