import { useEffect, useRef, useState } from "react";
import { useLoad } from "../api";
import { Skeleton } from "../components/Chrome";
import { HormuzCardBody } from "../components/HormuzCardBody";
import {
  DECISION_HELP, DECISION_TEXT, REASON_MAX, decisionBody, fetchHormuzReview, formProblem, saveDecision, settle,
  type CardView, type Decision, type DecisionBody, type DecisionView, type ReviewView,
} from "../hormuzReviews";
import { guardLeaving } from "../leave";
import "../library.css";
import "../eventChains.css";
import "../hormuzReview.css";

export const PAGE_SENTENCE = "Each card is the assistant's draft of one possible link from the report to a product, "
  + "labelled affected or may be affected. A card is not evidence that the disruption caused anything and is not a "
  + "forecast. Your decision is recorded in the review ledger, never in the card.";
const DISCARD_QUESTION = "Discard your unsaved decision on the Hormuz link cards page?";

type Draft = { decision: Decision | null; reason: string };
type Phase = "idle" | "sending" | "unconfirmed" | "locked";
type SaveState = { phase: Phase; message: string | null; sent: DecisionBody | null };
const IDLE: SaveState = { phase: "idle", message: null, sent: null };

/** Unsaved text is guarded on a link, Back or Forward and on the browser's own unload. */
function useUnsavedGuard(dirty: boolean) {
  const flag = useRef(false);
  flag.current = dirty;
  useEffect(() => guardLeaving(() => (flag.current ? DISCARD_QUESTION : null)), []);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
}

const when = (iso: string) => `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;

function DecisionHistory({ card }: { card: CardView }) {
  const number = (id: string | null) => card.decisions.find((item) => item.decision_id === id)?.sequence;
  const stateText = (item: DecisionView) => item.state === "current" ? "Current"
    : item.state === "superseded" ? `Superseded by decision ${number(item.superseded_by)}`
      : "On an earlier revision of the card";
  return (
    <section className="ec-part" aria-labelledby={`history-${card.id}`} data-history={card.id}>
      <h3 id={`history-${card.id}`}>Decisions on this card</h3>
      {card.decisions.length === 0 ? <p className="ec-none">No decision yet.</p> : (
        <ol className="hr-history">
          {card.decisions.map((item) => (
            <li key={item.decision_id} data-decision={item.decision} data-state={item.state}
                className={`hr-record is-${item.state}`}>
              <p className="hr-record-head">
                <strong>Decision {item.sequence}: {DECISION_TEXT[item.decision]}</strong>
                <span className="hr-tag">{stateText(item)}</span>
              </p>
              <p className="hr-meta">Revision {item.card.version}, labelled {item.label.replaceAll("_", " ")} ·
                {" "}{when(item.decided_at)} · {item.reviewer.public_name}</p>
              <p className="ec-own-text">{item.reason === "" ? <span className="hr-missing">No reason given.</span>
                : item.reason}</p>
              <details className="ec-basis">
                <summary>Bound to the revision and its evidence</summary>
                <p className="hr-id">Card SHA-256 {item.card.sha256}</p>
                <p className="hr-id">Evidence SHA-256 {item.evidence.sha256} ({item.evidence.items.length} items)</p>
              </details>
            </li>))}
        </ol>)}
    </section>
  );
}

function DecisionForm({ view, card, draft, setDraft, save, onSend, onCheck }: {
  view: ReviewView; card: CardView; draft: Draft; setDraft: (draft: Draft) => void; save: SaveState;
  onSend: (body: DecisionBody) => void; onCheck: () => void;
}) {
  const open = save.phase === "idle";
  const blocked = !view.owner.can_save ? view.owner.problem
    : view.history.state === "invalid" ? "The saved decisions cannot be verified, so nothing can be saved." : null;
  const problem = formProblem(card, draft.decision, draft.reason);
  const ready = open && blocked === null && problem === null;
  const rejecting = draft.decision === "rejected";
  return (
    <form className="ec-form hr-form" data-form="decision" onSubmit={(event) => {
      event.preventDefault();
      if (!ready || draft.decision === null) return;
      onSend(decisionBody(card, draft.decision, draft.reason));
    }}>
      <h3>Your decision on revision {card.card.version}</h3>
      {card.label === "may_be_affected" && (
        <p className="ec-note" data-note="hypothesis">This card is a hypothesis, so verified is not offered.
          Evidence checked confirms the cited evidence and keeps the label may be affected.</p>)}
      <fieldset className="ec-choices" disabled={!open}>
        <legend>Decision</legend>
        {card.allowed.map((item) => (
          <label key={item}>
            <input type="radio" name={`decision-${card.id}`} value={item} checked={draft.decision === item}
                   onChange={() => setDraft({ ...draft, decision: item })} />
            {" "}<strong>{DECISION_TEXT[item]}</strong>
            <span className="hr-help"> {DECISION_HELP[item]}</span>
          </label>))}
      </fieldset>
      <label className="ec-field">{rejecting ? "Reason (required for a rejection)" : "Note on what you checked (optional)"}
        <textarea dir="auto" value={draft.reason} maxLength={REASON_MAX} rows={3} readOnly={!open}
                  aria-required={rejecting} onChange={(event) => setDraft({ ...draft, reason: event.target.value })} />
      </label>
      <p className="ec-count">{draft.reason.length} of {REASON_MAX} characters</p>
      <p className="hr-public">Saved under the public reviewer name {view.owner.public_name ?? "(none set)"}.</p>
      <button type="submit" className="button" disabled={!ready}>
        {save.phase === "sending" ? "Saving…" : "Save decision"}</button>
      {blocked !== null && <p className="ec-blocked" data-blocked="">{blocked}</p>}
      {blocked === null && open && problem !== null && draft.decision !== null && (
        <p className="ec-blocked" data-problem="">{problem}</p>)}
      {save.message !== null && save.phase !== "unconfirmed" && (
        <p className="ec-message" role="status">{save.message}</p>)}
      {save.phase === "unconfirmed" && (
        <div className="ec-message is-unconfirmed" role="alert">
          <p><strong>Not confirmed.</strong> {save.message} This decision may or may not have been saved. Your text is
            kept, and nothing is sent again automatically. Check the saved decisions before saving again.</p>
          <button type="button" className="button" onClick={onCheck}>Check the saved decisions</button>
        </div>)}
    </form>
  );
}

/**
 * The owner's review of one report's Hormuz link cards (/link-cards/<anchor id>, administrators only; only the owner
 * the owner file names can save). One card at a time, chosen by its tab. The reply is shown only after the fail-closed
 * reader (hormuzReviews.ts) has accepted it; the last accepted view stays on screen while a reload runs, and each
 * card's unsent decision is kept per card, through tab changes and reloads.
 */
export function HormuzReviewPage({ anchor, search }: { anchor: string; search: string }) {
  const [loaded, retry] = useLoad((signal) => fetchHormuzReview(anchor, signal), `link-cards:${anchor}`);
  const [shown, setShown] = useState<ReviewView | null>(null);
  const [selected, setSelected] = useState<string | null>(() => new URLSearchParams(search).get("card"));
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [saves, setSaves] = useState<Record<string, SaveState>>({});
  useEffect(() => { document.title = "Hormuz link cards · Second Order"; }, []);
  useEffect(() => { if (loaded.state === "ready") setShown(loaded.data); }, [loaded]);
  useUnsavedGuard(Object.values(drafts).some((draft) => draft.decision !== null || draft.reason.trim() !== ""));

  if (shown === null) {
    if (loaded.state === "loading" || loaded.state === "ready") return <Skeleton />;
    return (
      <section className="state-panel" role="alert">
        <p>The Hormuz link cards could not be read: {loaded.message}</p>
        <button type="button" className="button" onClick={retry}>Try again</button>
      </section>
    );
  }
  const card = shown.cards.find((item) => item.id === selected) ?? shown.cards[0];
  const draft = drafts[card.id] ?? { decision: null, reason: "" };
  const save = saves[card.id] ?? IDLE;
  const setDraft = (next: Draft) => {
    setDrafts((all) => ({ ...all, [card.id]: next }));
    if (save.phase === "idle" && save.message !== null) setSaves((all) => ({ ...all, [card.id]: IDLE }));
  };
  const setSave = (id: string, next: SaveState) => setSaves((all) => ({ ...all, [id]: next }));
  const finish = (id: string, message: string) => {
    setSave(id, { phase: "idle", message, sent: null });
    setDrafts((all) => ({ ...all, [id]: { decision: null, reason: "" } }));
    retry();
  };

  async function send(target: CardView, body: DecisionBody) {
    setSave(target.id, { phase: "sending", message: null, sent: body });
    const reply = await saveDecision(anchor, target, body);
    if (reply.state === "ready") return finish(target.id, "Saved.");
    if (reply.state === "blocked") {
      const said = /[.!?]$/.test(reply.message) ? reply.message : `${reply.message}.`;
      setSave(target.id, { phase: "idle", message: `${said} The page has read the card again; your text is kept.`,
                           sent: null });
      retry();
      return;
    }
    if (reply.state === "unconfirmed") return setSave(target.id, { phase: "unconfirmed", message: reply.message, sent: body });
    setSave(target.id, { phase: "idle", message: reply.message, sent: null });
  }

  async function check(target: CardView) {
    const sent = (saves[target.id] ?? IDLE).sent;
    if (sent === null) return;
    setSave(target.id, { phase: "sending", message: null, sent });
    const read = await fetchHormuzReview(anchor);
    if (read.state !== "ready") {
      setSave(target.id, { phase: "unconfirmed", sent,
        message: `The saved decisions could not be read: ${read.state === "loading" ? "still loading." : read.message}` });
      return;
    }
    const outcome = settle(read.data, target.id, sent);
    if (outcome === "saved") return finish(target.id, "Saved.");
    if (outcome === "superseded") return finish(target.id, "Saved; a newer decision followed it.");
    if (outcome === "conflict" || outcome === "unverifiable") {
      setSave(target.id, { phase: "locked", sent: null, message: outcome === "conflict"
        ? "Another decision took this place in the history. Nothing was sent again; reload to see it."
        : "The saved decisions cannot be verified on this machine. Nothing was sent again." });
      return;
    }
    setSave(target.id, { phase: "idle", sent: null, message: "Not saved. Your text is kept; you may send it again." });
  }

  const report = shown.anchor;
  return (
    <article className="library-case hr-page" data-page="link-cards">
      <header className="library-case-header" aria-labelledby="hr-title">
        <p className="kicker">Hormuz link cards · owner review</p>
        <h1 id="hr-title">{report.title}</h1>
        <p className="hr-meta">{report.publisher} · {report.date} ·{" "}
          <a href={report.url} rel="noreferrer noopener" target="_blank">the report</a></p>
        <p className="thesis-disclaimer" data-sentence="page">{PAGE_SENTENCE}</p>
      </header>
      {loaded.state === "error" && (
        <p className="ec-error-banner" role="alert">The cards could not be refreshed: {loaded.message}{" "}
          <button type="button" className="button" onClick={retry}>Try again</button></p>)}
      {shown.history.state === "invalid" && (
        <p className="ec-invalid" role="alert" data-history-state="invalid">The saved decisions cannot be verified:
          {" "}{shown.history.problem} No decision is shown or can be saved until the ledger is whole again.</p>)}
      {!shown.owner.can_save && shown.history.state === "valid" && (
        <p className="ec-invalid" data-owner="read-only">{shown.owner.problem}</p>)}
      <div className="hr-tabs" role="tablist" aria-label="Cards of this report">
        {shown.cards.map((item) => (
          <button key={item.id} type="button" role="tab" id={`tab-${item.id}`} aria-controls={`panel-${item.id}`}
                  aria-selected={item.id === card.id} tabIndex={item.id === card.id ? 0 : -1}
                  className={`hr-tab${item.id === card.id ? " is-current" : ""}`} data-tab={item.id}
                  onClick={() => setSelected(item.id)}
                  onKeyDown={(event) => {
                    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
                    const at = shown.cards.findIndex((one) => one.id === item.id);
                    const next = shown.cards[(at + (event.key === "ArrowRight" ? 1 : shown.cards.length - 1))
                      % shown.cards.length];
                    setSelected(next.id);
                    document.getElementById(`tab-${next.id}`)?.focus();
                  }}>
            <span className="hr-tab-title">{item.title}</span>
            <span className="hr-tab-meta">{item.decisions.length === 0 ? "No decision yet"
              : DECISION_TEXT[item.decisions[item.decisions.length - 1].decision]}</span>
          </button>))}
      </div>
      <section className="ec-card hr-panel" role="tabpanel" id={`panel-${card.id}`} aria-labelledby={`tab-${card.id}`}
               key={card.id}>
        <h2>{card.title}</h2>
        <HormuzCardBody card={card.card} revisions={card.revisions.length} />
        <DecisionForm view={shown} card={card} draft={draft} setDraft={setDraft} save={save}
                      onSend={(body) => void send(card, body)} onCheck={() => void check(card)} />
        <DecisionHistory card={card} />
      </section>
    </article>
  );
}
