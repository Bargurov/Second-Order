// One owner write with its settling rules, shared by the Desk's closing and the event page's follow-up block: one send,
// and a lost reply is settled by reading the record that follows the sent parent (desk.ts `settleFollowUp`), never by
// sending again. Any error that is not a plain refusal, in the send or in the settling read, ends in "unknown" with
// the only offer being to check again; a phase never stays at "sending" or "settling".
import { useRef, useState } from "react";
import { clearsDraft, settleFollowUp, type SaveResult, type Sent, type StoredRecord } from "../desk";

/** idle: may send. sending, settling: nothing may be done. unknown: the outcome is not confirmed; only checking again
 * is offered. saved: the record is saved (a form may then be edited again). */
export type SavePhase = "idle" | "sending" | "settling" | "unknown" | "saved";

/** What a settling read says about a save whose reply was lost (desk.ts `Settled` is a `SettleOutcome<StoredRecord>`). */
export type SettleOutcome<R> = { state: "saved"; record: R } | { state: "not_saved" }
  | { state: "unknown"; message: string };

const UNEXPECTED = "Something unexpected went wrong while this was being saved.";

/** `S` is what a save is looked for as (default: the follow-ups ledger's `Sent`), `R` the record it finds. A caller that
 * saves to another ledger names its own `settle` (a GET, never a send) and `clears` (the one rule that a record is the
 * whole request); the defaults are the follow-ups', so the existing callers pass neither. */
export function useSettledSave<B, S = Sent, R = StoredRecord>(options: { send: (body: B) => Promise<SaveResult>;
  sentOf: (body: B) => S; notSaved: string; onSaved: (record: R) => void; onReload: () => void;
  settle?: (sent: S) => Promise<SettleOutcome<R>>;
  clears?: (outcome: SaveResult | SettleOutcome<R>, sent: S) => boolean }) {
  const [phase, setPhase] = useState<SavePhase>("idle");
  const [message, setMessage] = useState<string | null>(null);
  const [sent, setSent] = useState<S | null>(null);
  const busy = useRef(false);  // A second click before the first has been answered sends nothing.
  const { send, sentOf, notSaved, onSaved, onReload } = options;
  const settleWith = options.settle ?? (settleFollowUp as unknown as (sent: S) => Promise<SettleOutcome<R>>);
  const clears = options.clears
    ?? (clearsDraft as unknown as (outcome: SaveResult | SettleOutcome<R>, sent: S) => boolean);

  async function settle(which: S) {
    setPhase("settling");
    let outcome: SettleOutcome<R>;
    try {
      outcome = await settleWith(which);
    } catch {
      outcome = { state: "unknown", message: UNEXPECTED };
    }
    if (clears(outcome, which) && outcome.state === "saved") {
      setSent(null);
      setMessage(null);
      setPhase("saved");
      busy.current = false;
      onSaved(outcome.record);
    } else if (outcome.state === "not_saved") {
      setSent(null);
      setMessage(notSaved);
      setPhase("idle");
      busy.current = false;
      onReload();
    } else {
      setMessage(outcome.state === "unknown" ? outcome.message : UNEXPECTED);
      setPhase("unknown");
      busy.current = false;
    }
  }

  /** Send once. Returns true when the record is saved, false otherwise (a refusal keeps the words). */
  async function run(body: B): Promise<boolean> {
    if (busy.current || (phase !== "idle" && phase !== "saved")) return false;
    busy.current = true;
    setPhase("sending");
    setMessage(null);
    const which = sentOf(body);
    let result: SaveResult;
    try {
      result = await send(body);
    } catch {
      setSent(which);
      setMessage(UNEXPECTED);
      setPhase("unknown");
      busy.current = false;
      return false;
    }
    if (clears(result, which) && result.state === "saved") {
      setPhase("saved");
      busy.current = false;
      onSaved(result.record as R);
      return true;
    }
    if (result.state === "refused") {
      setMessage(result.detail);
      setPhase("idle");
      busy.current = false;
      if (result.status === 409 || result.status === 404) onReload();
      return false;
    }
    setSent(which);
    await settle(which);
    return false;
  }

  /** Check again: reads only, never sends. */
  function check() {
    if (sent === null || busy.current) return;
    busy.current = true;
    void settle(sent);
  }

  /** The owner edits: a message about the earlier text is cleared (an unsettled outcome stays). */
  function edited() {
    if (phase === "idle" || phase === "saved") {
      setMessage(null);
      if (phase === "saved") setPhase("idle");
    }
  }
  return { phase, message, run, check, edited, setMessage };
}
