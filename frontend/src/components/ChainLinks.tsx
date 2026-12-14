// The chain's links, in order (spec 8.4): each a numbered step of one kind, with the three voices kept apart (the
// source's words, the assistant's conditional text and computed figures, the owner's records) and every link's Rests on,
// Assumes and Missing. A withheld figure or quote shows its reason in its place.
import { claimParts, comparisonLines, currentLine, plainWord, sameData, thenHeading, voiceOf, withheldLine,
  withheldReason } from "../chainWords";
import type { ChainView, CurrentItem, ServedLink, Side } from "../chains";
import { officialLink } from "../inbox";

type Link = ServedLink;
const KIND_LABEL: Record<Link["kind"], string> = { event: "Event", computed: "Computed", mechanism: "Mechanism",
  exposure: "Exposure", stated: "Stated", not_held: "Not held" };

/** The claim marked inside its sentence. A claim the sentence does not hold (a thesis element's title and statement) is
 * shown beside the sentence; a missing part shows the reason the link served for it. */
export function MarkedClaim({ sentence, claim, reason }: { sentence: string | null; claim: string | null; reason: string }) {
  const parts = claimParts(sentence, claim);
  if (parts !== null) {
    return <p className="ch-claim" data-claim="" dir="auto">{parts[0]}<mark>{parts[1]}</mark>{parts[2]}</p>;
  }
  return (
    <>
      {claim !== null && <p className="ch-claim" data-claim="" dir="auto">Claim: <mark>{claim}</mark></p>}
      {sentence !== null && <p className="ch-claim" data-sentence="" dir="auto">{sentence}</p>}
      {claim === null && <p className="ch-withheld" data-claim="withheld">The claim is withheld: {reason}</p>}
    </>
  );
}

function SideBox({ side, heading, now }: { side: Side; heading: string; now?: boolean }) {
  const days = [side.retrieved_on === null ? null : `snapshot of ${side.retrieved_on}`,
    side.through === null ? null : `prices through ${side.through}`].filter((day) => day !== null).join(" · ");
  return (
    <div className={now ? "ch-now" : undefined} data-side={now ? "now" : "then"}>
      <span className="ch-h">{heading}{days === "" ? "" : ` · ${days}`}</span>
      {side.text !== null ? <span data-figure="">{side.text}</span>
        : <span className="ch-withheld" data-withheld="">{withheldLine(side.problem)}</span>}
    </div>
  );
}

/** One box when Then and Now hold the same data (one snapshot, or the same prices requested again with every series
 * compared and both sides filled), with the server's lines for it. Otherwise Then beside Now, each side with its own
 * figure or reason, and below them every line the server says about what was not compared. */
function Computed({ link, view }: { link: Extract<Link, { kind: "computed" }>; view: ChainView }) {
  const lines = link.change === null ? [] : comparisonLines(view);
  if (sameData(link)) {
    return (
      <div className="ch-one" data-same-data="">
        <SideBox side={link.now} heading="Then and now · the same data" now />
        {lines.map((line) => <p key={line} className="ch-meta" data-same-data-line="">{line}</p>)}
      </div>);
  }
  return (
    <>
      <div className="ch-then-now" data-then-now="">
        <SideBox side={link.then} heading={thenHeading(view.since.against)} />
        <SideBox side={link.now} heading="Now · the latest" now />
      </div>
      {lines.map((line) => <p key={line} className="ch-meta" data-compared-line="">{line}</p>)}
    </>
  );
}

/** A fuels item as the content holds it now: one line labelled as current, outside the approved basis. */
function Current({ current }: { current: CurrentItem | null }) {
  return current === null ? null : <p className="ch-meta" dir="auto" data-current="">{currentLine(current)}</p>;
}

function Event({ link }: { link: Extract<Link, { kind: "event" }> }) {
  return (
    <>
      <p className="ch-say" dir="auto" data-event-title="">{link.title || "An entry without a title"}</p>
      {link.excerpt !== null && link.excerpt !== "" && <p className="ch-say ch-quote" dir="auto">{link.excerpt}</p>}
      {link.link !== null && link.link !== "" && (
        <p className="ch-meta">{officialLink(link.link) ? <a href={link.link} target="_blank" rel="noreferrer">{link.link}</a>
          : <code>{link.link}</code>}</p>)}
      <p className="ch-meta">
        {link.version !== null && link.versions !== null ? `Version ${link.version} of ${link.versions}` : "Version not numbered"}
        {" · "}{plainWord(link.state)}
        {link.feed_timestamp_raw !== null && link.feed_timestamp_raw !== ""
          ? ` · feed timestamp ${link.feed_timestamp_raw}, not a verified release time` : ""}
      </p>
      {link.pinned !== null && (
        <p className="ch-meta" data-pinned="">As pinned: <span dir="auto">{link.pinned.title}
          {link.pinned.excerpt !== null && link.pinned.excerpt !== "" ? `: ${link.pinned.excerpt}` : ""}</span></p>)}
    </>
  );
}

function Mechanism({ link, names }: { link: Extract<Link, { kind: "mechanism" }>; names: Map<string, string> }) {
  const bears = link.bears_on.map((id) => names.get(id) ?? id);
  return (
    <>
      <p className="ch-say" dir="auto">{link.words ?? `The cited line is withheld: ${withheldReason(link)}`}</p>
      <Current current={link.current} />
      {bears.length > 0 && <p className="ch-meta" data-bears-on="">{link.role === "alternative" ? "Explains" : "Bears on"}: {bears.join(" · ")}</p>}
    </>
  );
}

function Exposure({ link, view }: { link: Extract<Link, { kind: "exposure" }>; view: ChainView }) {
  const shown = view.exposures.find((one) => one.id === link.id);
  const steps = (ids: string[]) => ids.map((id) => view.links.findIndex((one) => one.id === id) + 1).join(", ") || "none";
  return (
    <>
      <p className="ch-title-line"><strong>{link.name}</strong> <span className="ch-meta">({plainWord(link.of)})</span></p>
      <MarkedClaim sentence={link.sentence} claim={link.claim} reason={withheldReason(link)} />
      {shown !== undefined && <p className="ch-meta">Main: step {steps(shown.main)} · offsets: step {steps(shown.offsets)}</p>}
      {link.conditions.length > 0 && <p className="ch-meta">Conditions: {link.conditions.join("; ")}</p>}
      {link.lag !== null && <p className="ch-meta">Lag: {link.lag.text}{link.lag.sourced ? "" : " (not sourced)"}</p>}
      <Current current={link.current} />
    </>
  );
}

function Body({ link, view, names }: { link: Link; view: ChainView; names: Map<string, string> }) {
  switch (link.kind) {
    case "event": return <Event link={link} />;
    case "computed": return <Computed link={link} view={view} />;
    case "mechanism": return <Mechanism link={link} names={names} />;
    case "exposure": return <Exposure link={link} view={view} />;
    case "stated": return (
      <>
        <p className="ch-say" dir="auto">{link.passage}</p>
        {link.quote !== null ? <p className="ch-say ch-quote" dir="auto">{link.quote}</p>
          : <p className="ch-withheld" data-withheld="">{withheldLine(link.problem)}</p>}
        {link.where !== null && <p className="ch-meta">{link.where}</p>}
      </>);
    default: return <p className="ch-say" dir="auto">{link.text}</p>;
  }
}

function LinkItem({ link, view, names }: { link: Link; view: ChainView; names: Map<string, string> }) {
  const role = link.kind === "mechanism" ? link.role : null;
  return (
    <li className="ch-link" data-link={link.id} data-step={link.step} data-kind={link.kind}
        {...(role === null ? {} : { "data-role": role })}>
      <div>
        <span className="ch-kind" data-kind-label="">{KIND_LABEL[link.kind]}</span>
        {role !== null && <span className={`ch-role${role === "offsetting" ? " is-off" : ""}`}>{role}</span>}
        <span className="ch-voice" data-voice="">{voiceOf(link)}</span>
        {link.label !== null && <p className="ch-meta" dir="auto">{link.label}</p>}
        <Body link={link} view={view} names={names} />
        <dl className="ch-tri">
          <div><dt className="ch-h">Rests on</dt><dd>{link.rests_on.text}{" "}<span className="ch-meta">({plainWord(link.rests_on.state)})</span></dd></div>
          <div><dt className="ch-h">Assumes</dt><dd>{link.assumes.map((line) => <span key={line} className="ch-line">{line}</span>)}</dd></div>
          <div><dt className="ch-h">Missing</dt><dd className="ch-miss">{link.missing.map((line) => <span key={line} className="ch-line">{line}</span>)}</dd></div>
        </dl>
      </div>
    </li>
  );
}

export function ChainLinks({ view }: { view: ChainView }) {
  // What a mechanism's `bears_on` names: an exposure by its name, any other line by its step.
  const names = new Map(view.links.map((link) => [link.id, link.kind === "exposure" ? link.name : `step ${link.step}`]));
  return <ol className="ch-links" data-links="">{view.links.map((link) => <LinkItem key={link.id} link={link} view={view}
                                                                                   names={names} />)}</ol>;
}
