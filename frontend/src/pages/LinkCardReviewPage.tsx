import { useEffect, useRef, useState } from "react";
import { useLoad } from "../api";
import { Skeleton } from "../components/Chrome";
import { LinkCardBody, LinkCardByline, LinkCardHypothesis, LinkCardWeaken } from "../components/LinkCardBody";
import { LinkCardKeyEvidence, LinkCardMechanism, LinkCardUncertain } from "../components/LinkCardEvidence";
import {
  accessText, evidenceFirst, keyEvidence, pageTitle, shortPublisher, shownDate, tabTitles, uncertainty,
} from "../linkCardLayout";
import {
  DECISION_HELP, DECISION_TEXT, REASON_MAX, decisionBody, decisionStateText, decisionStatus, fetchLinkCardReview,
  formProblem, saveDecision, settle, type CardView, type Decision, type DecisionBody, type ReviewView,
} from "../linkCardReviews";
import { guardLeaving } from "../leave";
import { Link } from "../router";
import "../library.css";
import "../linkCards.css";

export const PAGE_SENTENCE = "Each card is the assistant's draft of one possible link from the report to a product, "
  + "labelled affected or may be affected. A card is not evidence that the disruption caused anything and is not a "
  + "forecast. Your decision is recorded in the review ledger, never in the card.";
const DISCARD_QUESTION = "Discard your unsaved decision on the link cards page?";
/** The phone width at which a card without a drawn flow shows its key evidence before its mechanism. */
const PHONE = "(max-width: 640px)";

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

/** Whether the window is phone-wide, kept current as it changes, so the reading order in the page follows the eye. */
function usePhone() {
  const [phone, setPhone] = useState(() => window.matchMedia(PHONE).matches);
  useEffect(() => {
    const media = window.matchMedia(PHONE);
    const change = () => setPhone(media.matches);
    change();
    media.addEventListener("change", change);
    return () => media.removeEventListener("change", change);
  }, []);
  return phone;
}

const when = (iso: string) => `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;
const stateClass = (state: string) => state === "Rejected" ? " is-rejected"
  : state === "Evidence checked" || state === "Verified" ? " is-decided" : "";

function DecisionHistory({ card }: { card: CardView }) {
  if (card.decisions.length === 0) return null;
  return (
    <section className="lc-history" aria-labelledby={`decisions-${card.id}`} data-history={card.id}>
      <h3 className="lc-kicker" id={`decisions-${card.id}`}>History · {card.decisions.length} decision
        {card.decisions.length === 1 ? "" : "s"}</h3>
      <ol className="lc-records">
        {card.decisions.map((item) => (
          <li key={item.decision_id} data-decision={item.decision} data-state={item.state}
              className={`lc-record is-${item.state}`}>
            <p className="lc-record-head">
              <span className="lc-record-what">Decision {item.sequence}: {DECISION_TEXT[item.decision]}</span>
              <span className="lc-record-state">{decisionStateText(card, item)}</span>
            </p>
            <p className="lc-record-meta">Revision {item.card.version}, labelled {item.label.replaceAll("_", " ")} ·
              {" "}{when(item.decided_at)} · {item.reviewer.public_name}</p>
            <p className="lc-record-reason">{item.reason === "" ? <span className="lc-missing">No reason given.</span>
              : item.reason}</p>
            <details>
              <summary>Bound to revision {item.card.version} and its evidence</summary>
              <p className="lc-id">Card SHA-256 {item.card.sha256}</p>
              <p className="lc-id">Evidence SHA-256 {item.evidence.sha256} ({item.evidence.items.length} items)</p>
            </details>
          </li>))}
      </ol>
    </section>
  );
}

function DecisionForm({ view, card, draft, setDraft, save, onSend, onCheck }: {
  view: ReviewView; card: CardView; draft: Draft; setDraft: (draft: Draft) => void; save: SaveState;
  onSend: (body: DecisionBody) => void; onCheck: () => void;
}) {
  const open = save.phase === "idle";
  const problem = formProblem(card, draft.decision, draft.reason);
  const ready = open && problem === null;
  const rejecting = draft.decision === "rejected";
  return (
    <form className="lc-form" data-form="decision" id={`decide-${card.id}`} onSubmit={(event) => {
      event.preventDefault();
      if (!ready || draft.decision === null) return;
      onSend(decisionBody(card, draft.decision, draft.reason));
    }}>
      {card.label === "may_be_affected" && (
        <p className="lc-hint" data-note="hypothesis">This card is a hypothesis, so verified is not offered. Evidence
          checked confirms the cited evidence and keeps the label may be affected.</p>)}
      <fieldset className="lc-choices" disabled={!open}>
        <legend className="lc-kicker">Your decision on revision {card.card.version}</legend>
        {card.allowed.map((item) => (
          <label key={item} className="lc-choice">
            <input type="radio" name={`decision-${card.id}`} value={item} checked={draft.decision === item}
                   onChange={() => setDraft({ ...draft, decision: item })} />
            <span><strong>{DECISION_TEXT[item]}</strong><span className="lc-help">{DECISION_HELP[item]}</span></span>
          </label>))}
      </fieldset>
      <label className="lc-field">{rejecting ? "Reason (required for a rejection)" : "Note on what you checked (optional)"}
        <textarea dir="auto" value={draft.reason} maxLength={REASON_MAX} rows={3} readOnly={!open}
                  aria-required={rejecting} onChange={(event) => setDraft({ ...draft, reason: event.target.value })} />
      </label>
      <p className="lc-count">{draft.reason.length} of {REASON_MAX} characters</p>
      <p className="lc-public">Saved under the public reviewer name {view.owner.public_name ?? "(none set)"}.</p>
      <div className="lc-save">
        <button type="submit" className="button" disabled={!ready}>{save.phase === "sending" ? "Saving…" : "Save decision"}</button>
      </div>
      {open && problem !== null && draft.decision !== null && <p className="lc-problem" data-problem="">{problem}</p>}
      {save.message !== null && save.phase !== "unconfirmed" && <p className="lc-message" role="status">{save.message}</p>}
      {save.phase === "unconfirmed" && (
        <div className="lc-message is-unconfirmed" role="alert">
          <p><strong>Not confirmed.</strong> {save.message} This decision may or may not have been saved. Your text is
            kept, and nothing is sent again automatically. Check the saved decisions before saving again.</p>
          <button type="button" className="button" onClick={onCheck}>Check the saved decisions</button>
        </div>)}
    </form>
  );
}

/**
 * The owner's review, quiet beside the research: the card's decision state once, then why this reader cannot save (with
 * any setup steps behind "How to enable reviews"), or the form; then the history.
 */
function ReviewColumn(props: {
  view: ReviewView; card: CardView; draft: Draft; setDraft: (draft: Draft) => void; save: SaveState;
  onSend: (body: DecisionBody) => void; onCheck: () => void;
}) {
  const { view, card } = props;
  const state = decisionStatus(view, card);
  const access = view.owner.can_save ? null : accessText(view.owner.problem ?? "This account cannot save a decision.");
  return (
    <aside className="lc-review" id={`review-${card.id}`} aria-label="Your review" data-review-state="">
      <div className="lc-review-inner">
        <div>
          <p className="lc-kicker">Owner review · revision {card.card.version}</p>
          <p className={`lc-state${stateClass(state)}`} id={`history-${card.id}`} data-history-note="">{state}</p>
          {view.history.state === "invalid"
            ? <p className="lc-why" data-blocked="">The saved decisions cannot be verified, so nothing can be saved.</p>
            : access !== null ? <>
              <p className="lc-why" data-blocked=""><strong>Read only.</strong> {access.first}</p>
              {access.rest !== "" && (
                <details className="lc-enable" data-enable="">
                  <summary>How to enable reviews</summary>
                  <div className="lc-enable-body">
                    <p>{access.rest}</p>
                    {access.example !== null && <code>{access.example}</code>}
                  </div>
                </details>)}
            </> : <DecisionForm {...props} />}
        </div>
        {card.decisions.length > 0 && <div><DecisionHistory card={card} /></div>}
      </div>
    </aside>
  );
}

/**
 * The owner's review of one report's link cards (/link-cards/<anchor id>, administrators only; only the owner
 * the owner file names can save). One card at a time, chosen by its tab, read as one research page. The reply is shown
 * only after the fail-closed reader (linkCardReviews.ts) has accepted it; the last accepted view stays on screen while a
 * reload runs, and each card's unsent decision is kept per card, through tab changes and reloads.
 */
export function LinkCardReviewPage({ anchor, search }: { anchor: string; search: string }) {
  const [loaded, retry] = useLoad((signal) => fetchLinkCardReview(anchor, signal), `link-cards:${anchor}`);
  const [shown, setShown] = useState<ReviewView | null>(null);
  const [selected, setSelected] = useState<string | null>(() => new URLSearchParams(search).get("card"));
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [saves, setSaves] = useState<Record<string, SaveState>>({});
  const phone = usePhone();
  useEffect(() => { document.title = "Link cards · Second Order"; }, []);
  useEffect(() => { if (loaded.state === "ready") setShown(loaded.data); }, [loaded]);
  useUnsavedGuard(Object.values(drafts).some((draft) => draft.decision !== null || draft.reason.trim() !== ""));

  if (shown === null) {
    if (loaded.state === "loading" || loaded.state === "ready") return <Skeleton />;
    return (
      <section className="state-panel" role="alert">
        <p>The link cards could not be read: {loaded.message}</p>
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
    const read = await fetchLinkCardReview(anchor);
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
  const titles = shown.cards.map((item) => item.title);
  const short = tabTitles(titles);
  const keyItems = keyEvidence(card.card);
  const historyId = `history-${card.id}`;
  const mechanism = <LinkCardMechanism key="mechanism" card={card.card} cardSha256={card.binding.card_sha256}
                                       keyItems={keyItems} />;
  const evidence = [<LinkCardKeyEvidence key="evidence" card={card.card} keyItems={keyItems} />,
    <LinkCardUncertain key="uncertain" card={card.card} keyItems={keyItems} />];
  const reading = phone && evidenceFirst(card.card, keyItems, card.binding.card_sha256)
    ? [...evidence, mechanism] : [mechanism, ...evidence];
  return (
    <article className="lc-page" data-page="link-cards">
      <header className="lc-head" aria-labelledby="lc-title">
        <div className="lc-crumbs">
          <nav className="library-crumbs crumb-trail" aria-label="Breadcrumb" data-crumbs="link-cards">
            <ol><li><Link to="/">Events</Link></li><li><span aria-current="page">Link cards</span></li></ol>
          </nav>
          {!shown.owner.can_save && shown.history.state === "valid" && (
            <a href={`#review-${card.id}`} className="lc-readonly" data-owner="read-only"
               title={shown.owner.problem ?? undefined}>Read only<span aria-hidden="true">{" "}↓</span></a>)}
        </div>
        <h1 id="lc-title">{pageTitle(titles)}</h1>
        <p className="lc-report" data-report="">
          <span className="lc-wide"><span className="lc-report-pub">{shortPublisher(report.publisher)}</span>{" · "}
            <a href={report.url} rel="noreferrer noopener" target="_blank" title={report.publisher}>{report.title}
              <span aria-hidden="true"> ↗</span></a>{" · "}<time dateTime={report.date}>{shownDate(report.date)}</time></span>
          <span className="lc-narrow"><a href={report.url} rel="noreferrer noopener" target="_blank"
               title={report.title}>{shortPublisher(report.publisher)} report<span aria-hidden="true"> ↗</span></a>
            {" · "}<time dateTime={report.date}>{shownDate(report.date)}</time></span>
        </p>
        <div className="lc-tabs" role="tablist" aria-label="Cards of this report">
          {shown.cards.map((item, at) => {
            const state = decisionStatus(shown, item);
            return (
              <button key={item.id} type="button" role="tab" id={`tab-${item.id}`} aria-controls={`panel-${item.id}`}
                      aria-selected={item.id === card.id} tabIndex={item.id === card.id ? 0 : -1}
                      className={`lc-tab${item.id === card.id ? " is-current" : ""}`} data-tab={item.id}
                      onClick={() => setSelected(item.id)}
                      onKeyDown={(event) => {
                        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
                        const index = shown.cards.findIndex((one) => one.id === item.id);
                        const next = shown.cards[(index + (event.key === "ArrowRight" ? 1 : shown.cards.length - 1))
                          % shown.cards.length];
                        setSelected(next.id);
                        document.getElementById(`tab-${next.id}`)?.focus();
                      }}>
                <span className="lc-tab-title" title={item.title}>{short[at]}</span>
                <span className={`lc-tab-meta${stateClass(state)}`} data-tab-status="">{state}</span>
              </button>);
          })}
        </div>
      </header>
      {loaded.state === "error" && (
        <p className="lc-banner" role="alert">The cards could not be refreshed: {loaded.message}{" "}
          <button type="button" className="button" onClick={retry}>Try again</button></p>)}
      {shown.history.state === "invalid" && (
        <p className="lc-banner" role="alert" data-history-state="invalid">The saved decisions cannot be verified:
          {" "}{shown.history.problem} No decision is shown or can be saved until the ledger is whole again.</p>)}
      <section className="lc-panel" role="tabpanel" id={`panel-${card.id}`} aria-labelledby={`tab-${card.id}`}
               key={card.id} data-card={card.id}>
        <h2 className="lc-sr">{card.title}</h2>
        <div className="lc-layout">
          <div className="lc-main">
            <LinkCardHypothesis card={card.card} revisions={card.revisions.length} historyId={historyId} />
            {reading}
            <LinkCardWeaken card={card.card} />
            <LinkCardByline card={card.card} revisions={card.revisions.length} historyId={historyId} place="after" />
            <p className="lc-sentence" data-sentence="page">{PAGE_SENTENCE}</p>
            <LinkCardBody card={card.card} moreQuestions={uncertainty(card.card, keyItems).more} />
          </div>
          <ReviewColumn view={shown} card={card} draft={draft} setDraft={setDraft} save={save}
                        onSend={(body) => void send(card, body)} onCheck={() => void check(card)} />
        </div>
      </section>
    </article>
  );
}
