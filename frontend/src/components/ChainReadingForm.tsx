// Your reading (spec 6.2, 6.4): one judgment per exposure for each horizon, and one line. The draft lives in this
// component's own state, so a reload never loses it. Nothing is sent without a click. Any 409 keeps the draft and the
// view this page showed when it sent, and the view reloads: while the basis it now holds differs from the one shown,
// what changed is listed above the form with the server's sentence (chainSave `changeBox`); otherwise the server's own
// message is shown. A form that closes on the reload still shows the kept draft, read-only. A lost reply is settled by
// reading the saved records, never by sending again.
import { useRef, useState, type FormEvent } from "react";
import { NEEDS_APPROVAL } from "../chainWords";
import { changeBox, clearsChain, keptDraftLines, keptOn409, newRequestId, readingBody, sendChain, settleChain,
  type ChainRecord, type ChainSent, type Kept409, type ReadingBody } from "../chainSave";
import type { ChainView, Horizon, Judgment } from "../chains";
import { PERSONAL_MARK } from "../personalMark";
import { serverTrim } from "../serverText";
import { ChainExposures, SavedReading, type Picks } from "./ChainExposures";
import { ChainSaveStatus } from "./ChainSaveStatus";
import { useUnsavedGuard } from "./ResearchNotes";
import { useSettledSave } from "./settledSave";

export const MAX_LINE = 280;
const NOT_SAVED = "Not saved: the saved readings hold no such record. Your draft is kept; you may save it again.";
const KEPT = "Your draft, not saved; it is shown here so it can be copied:";

export function ChainReadingForm({ view, onReload }: { view: ChainView; onReload: () => void }) {
  const [picks, setPicks] = useState<Picks>({});
  const [line, setLine] = useState("");
  const [kept, setKept] = useState<Kept409 | null>(null);
  // The view this page showed when the save was sent is what the reloaded view is compared with.
  const sentView = useRef(view);
  const clear = () => { setPicks({}); setLine(""); setKept(null); };
  const sentOf = (body: ReadingBody): ChainSent => ({ kind: "readings", body, viewerId: view.viewer.user_id });
  const save = useSettledSave<ReadingBody, ChainSent, ChainRecord>({
    send: async (body) => {
      const result = await sendChain(view.chain.id, sentOf(body));
      const found = keptOn409(result, sentView.current);
      if (found !== null) setKept(found);
      return result;
    },
    sentOf, notSaved: NOT_SAVED, onReload,
    onSaved: () => { clear(); onReload(); },
    settle: (sent) => settleChain(view.chain.id, sent), clears: clearsChain });
  const dirty = Object.keys(picks).length > 0 || line.trim() !== "";
  useUnsavedGuard(dirty);

  const approved = view.binding.approval_id !== null;
  const open = approved && view.history.state === "valid";
  const busy = save.phase !== "idle" && save.phase !== "saved";
  const box = changeBox(kept, view);
  const message = box !== null && save.message === box.message ? null : save.message;

  function pick(id: string, horizon: Horizon, judgment: Judgment) {
    save.edited();
    setPicks((now) => ({ ...now, [id]: { ...now[id], [horizon]: judgment } }));
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!open || busy) return;
    sentView.current = view;
    setKept(null);
    void save.run(readingBody(view, { judgments: picks, line: serverTrim(line) }, newRequestId()));
  }

  return (
    <div data-reading-form={open ? "open" : "closed"}>
      {view.reading !== null && <SavedReading view={view} reading={view.reading} />}
      {/* The change box follows the kept view, not the message: it stays while the owner edits, until a save succeeds
          or the box is dismissed, and it stays when the reload closes the form. */}
      {box !== null && (
        <div className="ch-refused" role="alert" data-basis-changed="">
          <p><b>{box.message}</b></p>
          <p className="ch-meta">What changed since this page loaded:</p>
          <ul data-basis-changes="">{box.lines.map((text) => <li key={text}>{text}</li>)}</ul>
          <p className="desk-actions"><button type="button" className="desk-button is-quiet" data-dismiss-changes=""
            onClick={() => setKept(null)}>Dismiss</button></p>
        </div>)}
      {!open && <p className="ch-meta" data-reading-closed="">{view.history.state === "invalid"
        ? `The saved records cannot be verified, so no reading is saved here: ${view.history.problem}` : NEEDS_APPROVAL}
        {dirty ? " Your draft is kept." : ""}</p>}
      {!open && dirty && (
        <div className="ch-owner" data-kept-draft="">
          <p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
          <p className="ch-meta">{KEPT}</p>
          <ul className="ch-saved-picks">{keptDraftLines(view, { judgments: picks, line }).map((text) => (
            <li key={text} dir="auto">{text}</li>))}</ul>
        </div>)}
      {!open && <ChainSaveStatus phase={save.phase} kind="reading" onCheck={save.check} message={message} />}
      {open && (
        <form onSubmit={submit} data-form="reading">
          <ChainExposures view={view} picks={picks} onPick={pick} disabled={busy} />
          <div className="ch-owner" data-owner="line">
            <p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
            <label className="ch-label" htmlFor="ch-reading-line">Your line: one line in your own words, Hebrew or English
              (up to {MAX_LINE} characters)</label>
            <input id="ch-reading-line" type="text" className="ch-input" dir="auto" maxLength={MAX_LINE} value={line}
                   disabled={busy} data-reading-line-input=""
                   onChange={(event) => { save.edited(); setLine(event.target.value); }} />
          </div>
          <p className="desk-actions">
            <button type="submit" className="desk-button" data-save-reading="" disabled={busy}>Save reading</button>
          </p>
          <ChainSaveStatus phase={save.phase} kind="reading" onCheck={save.check} message={message} />
        </form>)}
    </div>
  );
}
