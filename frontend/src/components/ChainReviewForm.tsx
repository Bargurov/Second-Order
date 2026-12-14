// Your review (spec 6.1): approved or needs revision, with notes, bound to the chain version on screen and to the latest
// review. Approved may be saved only on the latest version while the state is Available or Newer data is held; the
// server decides, and its own message is shown when it refuses. The draft stays in this component until it is saved.
import { useEffect, useState, type FormEvent } from "react";
import { approvalLabel } from "../chainWords";
import { clearsChain, newRequestId, reviewBody, sendChain, settleChain, type ChainRecord, type ChainSent,
  type ReviewBody, type ReviewDraft } from "../chainSave";
import type { ChainView } from "../chains";
import { PERSONAL_MARK } from "../personalMark";
import { serverTrim } from "../serverText";
import { ChainSaveStatus } from "./ChainSaveStatus";
import { useUnsavedGuard } from "./ResearchNotes";
import { useSettledSave } from "./settledSave";

export const MAX_NOTES = 1000;
const NOT_SAVED = "Not saved: the saved reviews hold no such record. Your notes are kept; you may save them again.";
const CANNOT_APPROVE = "A version is approved only while its state is Available or Newer data is held.";

export function ChainReviewForm({ view, onReload }: { view: ChainView; onReload: () => void }) {
  const [status, setStatus] = useState<ReviewDraft["status"] | null>(null);
  const [notes, setNotes] = useState("");
  const sentOf = (body: ReviewBody): ChainSent => ({ kind: "reviews", body, viewerId: view.viewer.user_id });
  const save = useSettledSave<ReviewBody, ChainSent, ChainRecord>({
    send: (body) => sendChain(view.chain.id, sentOf(body)), sentOf, notSaved: NOT_SAVED, onReload,
    onSaved: () => { setNotes(""); setStatus(null); onReload(); },
    settle: (sent) => settleChain(view.chain.id, sent), clears: clearsChain });
  useUnsavedGuard(notes.trim() !== "" || status !== null);
  const busy = save.phase !== "idle" && save.phase !== "saved";
  const valid = view.history.state === "valid";
  const mayApprove = view.chain.state === "available" || view.chain.state === "newer_held";
  const approval = view.approval;
  // Approved cannot be saved after a reload says so: a choice of it is cleared, never kept to be sent.
  useEffect(() => { if (!mayApprove && status === "approved") setStatus(null); }, [mayApprove, status]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!valid || busy || status === null) return;
    void save.run(reviewBody(view, { status, notes: serverTrim(notes) }, newRequestId()));
  }

  return (
    <div data-review-form={valid ? "open" : "closed"}>
      <div className="ch-owner" data-owner="review" data-approval={approval.state ?? "unverified"}>
        <p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
        <p className="ch-line" data-approval-state="">This version is {approvalLabel(approval.state)}.</p>
        {approval.review_id !== null && approval.notes !== null && (
          <p className="ch-meta">Review saved {approval.saved_at} by {approval.account?.username}:{" "}
            <span className="ch-own" dir="auto" data-review-notes="">{approval.notes}</span></p>)}
      </div>
      {!valid ? <p className="ch-meta" data-review-closed="">The saved records cannot be verified, so no review is saved
        here: {view.history.problem}</p> : (
        <form onSubmit={submit} data-form="review">
          <fieldset className="ch-choice" disabled={busy}>
            <legend>Your review</legend>
            <label className="ch-pick"><input type="radio" name="review-status" value="approved" data-status="approved"
              checked={status === "approved"} disabled={!mayApprove}
              onChange={() => { save.edited(); setStatus("approved"); }} /> approved</label>
            <label className="ch-pick"><input type="radio" name="review-status" value="needs_revision"
              data-status="needs_revision" checked={status === "needs_revision"}
              onChange={() => { save.edited(); setStatus("needs_revision"); }} /> needs revision</label>
          </fieldset>
          {!mayApprove && <p className="ch-meta" data-cannot-approve="">{CANNOT_APPROVE}</p>}
          <label className="ch-label" htmlFor="ch-review-notes">Notes (up to {MAX_NOTES} characters)</label>
          <textarea id="ch-review-notes" className="ch-input" dir="auto" rows={3} maxLength={MAX_NOTES} value={notes}
                    disabled={busy} data-review-notes-input=""
                    onChange={(event) => { save.edited(); setNotes(event.target.value); }} />
          <p className="desk-actions">
            <button type="submit" className="desk-button" data-save-review="" disabled={busy || status === null}>Save review</button>
          </p>
          <ChainSaveStatus phase={save.phase} kind="review" onCheck={save.check} message={save.message} />
        </form>)}
    </div>
  );
}
