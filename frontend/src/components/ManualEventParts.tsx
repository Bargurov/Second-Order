// The parts of a manual event's page that read the view (spec 7), each with its data-section: sourced claims (the
// sources' own words), what was measured (one row per cited observation; the crack has no figure, only a line and a
// link), what was not measured, and the possible explanations; then the aside: In Fuels, Before and after, Chain and
// Versions. A claim or measurement that cannot be verified says so and shows no content or value.
import type { ReactNode } from "react";
import type { ManualEventView } from "../manualEvent";
import { fuelsHref } from "../manualEventReturn";
import { anchorWords, chainPath, crackLine, measurementRow, memberTimes, PAGE_SECTIONS, versionLinks } from "../manualEventWords";
import { Link } from "../router";

const TITLES = Object.fromEntries(PAGE_SECTIONS.map((one) => [one.key, one]));
const CANNOT = "cannot be verified";

function Section({ part, kicker, children }: { part: "S" | "PC" | "M" | "E"; kicker: string; children: ReactNode }) {
  const { attribute, title } = TITLES[part];
  return (
    <section className="me-block" data-section={attribute} data-block={part} aria-labelledby={`me-${attribute}`}>
      <p className="me-kicker"><span className="me-letters" aria-hidden="true">{part === "PC" ? "P C" : part}</span>{kicker}</p>
      <h2 id={`me-${attribute}`}>{title}</h2>
      {children}
    </section>
  );
}

const memberOf = (view: ManualEventView, ref: string) => view.members.find((line) => line.ref === ref);

export function SourcedClaims({ view }: { view: ManualEventView }) {
  return (
    <Section part="S" kicker="Sourced claims · the sources' own words">
      {view.reported.length === 0 && <p className="me-empty">The event states no sourced claim.</p>}
      {view.reported.map((one, at) => {
        const member = memberOf(view, one.member)!;
        const times = member.state === "verified" ? memberTimes(member) : null;
        return (
          <div className="me-claim" key={`${one.member}:${at}`} data-claim={one.state}>
            {one.state === "verified" ? <blockquote data-quote="">“{one.quote}”</blockquote>
              : <p className="me-cannot" data-cannot-verify="">{CANNOT}: {one.problem}</p>}
            <p className="me-meta"><span data-claim-source="">{member.title ?? member.entry_id}</span>
              {times !== null && <> · <span>{times.published}</span></>}
              {one.state === "verified" && <> · <span className="me-label">Period the source states</span>{" "}
                <span data-period="">“{one.period}”</span></>}</p>
          </div>);
      })}
    </Section>
  );
}

export function MeasuredBlock({ view }: { view: ManualEventView }) {
  const crack = crackLine(view.id, view.version);
  return (
    <Section part="PC" kicker="From the stored EIA series · never typed in the event file">
      <table className="me-table" data-measured-table="">
        <thead><tr><th scope="col">Series</th><th scope="col">Observation</th><th scope="col">Value</th>
          <th scope="col">Change, computed here</th><th scope="col">Retrieved</th><th scope="col">In Fuels</th></tr></thead>
        <tbody>
          {view.measured.map((line, at) => {
            const row = measurementRow(line, view.id, view.version);
            return (
              <tr key={`${line.series}:${line.observed}:${at}`} data-measurement={line.kind} data-state={row.state}>
                <td data-label="Series" data-cell="series"><span className="me-name" data-series-name="">{row.name}</span>
                  <span className="me-ids"><span data-series-id="">{row.seriesId}</span> · snapshot{" "}
                    <span data-snapshot="">{row.snapshot}</span></span></td>
                <td data-label="Observation" data-cell="observed" data-observed="">{row.observed}</td>
                {row.state === "verified" ? <>
                  <td data-label="Value" data-cell="value" data-value="">{row.value}</td>
                  <td data-label="Change, computed here" data-cell="change" data-change="">{row.change ?? "—"}</td>
                  <td data-label="Retrieved" data-cell="retrieved" data-retrieved="">{row.retrieved}</td></>
                  : <td colSpan={3} data-cell="problem" data-cannot-verify="">{CANNOT}: {row.problem}</td>}
                <td data-label="In Fuels" data-cell="in-fuels"><Link to={row.href} data-in-fuels="">{row.linkLabel}</Link></td>
              </tr>);
          })}
          <tr data-crack="">
            <td data-label="Series" data-cell="series"><span className="me-name">{crack.label}</span></td>
            <td colSpan={4} data-cell="crack" data-crack-text="">{crack.text}</td>
            <td data-label="In Fuels" data-cell="in-fuels"><Link to={crack.href} data-in-fuels="" data-crack-link="">The barrel ›</Link></td>
          </tr>
        </tbody>
      </table>
      <p className="me-note" data-measured-note="">Each row is one series, one stored snapshot and one exact observation date,
        read when the page opens; the event file holds no figure. Publication date not given by EIA for these series. A
        measurement that no longer verifies says "{CANNOT}" on its own row.</p>
    </Section>
  );
}

export function NotMeasured({ view }: { view: ManualEventView }) {
  return (
    <Section part="M" kicker="Stated by a report · no stored series holds it">
      {view.not_measured.length === 0 && <p className="me-empty">Every figure the sources state is measured above.</p>}
      {view.not_measured.map((one, at) => (
        <p key={at} className="me-gap" data-not-measured=""><span className="me-name">{one.what}</span>
          {one.series !== null && <span className="me-ids"> ({one.series})</span>}. {one.why}</p>))}
    </Section>
  );
}

export function Explanations({ view }: { view: ManualEventView }) {
  return (
    <Section part="E" kicker="Possible explanations · not established by this page">
      {view.explanations.map((one, at) => (
        <div className="me-claim" key={at} data-explanation="">
          <p className="me-explain">{one.text}</p>
          {one.stated_by.length === 0 && <p className="me-meta" data-draft=""><span className="me-label">Assistant draft, not
            reviewed</span> No source states it.</p>}
          {one.stated_by.map((stated, place) => {
            const member = memberOf(view, stated.member)!;
            const times = member.state === "verified" ? memberTimes(member) : null;
            return (
              <p key={place} className="me-meta" data-stated-by={stated.state}>
                <span className="me-label">Stated by {member.title ?? member.entry_id}{times !== null && `, ${times.published}`}</span>{" "}
                {stated.state === "verified" ? <span>“{stated.quote}”</span> : <span className="me-cannot">{CANNOT}</span>}</p>);
          })}
        </div>))}
    </Section>
  );
}

export function EventAside({ view }: { view: ManualEventView }) {
  const slot = anchorWords(view);
  const link = (anchor: "prices" | "weekly" | "barrel", text: string) => (
    <li><Link to={fuelsHref(view.id, view.version, anchor)} data-in-fuels={anchor}>{text} ›</Link></li>);
  return (
    <aside className="me-aside" aria-label="Around this event">
      <section data-aside="in-fuels"><h2>In Fuels</h2>
        <ul className="me-links">{link("prices", "Prices: Brent, gasoline, diesel")}
          {link("weekly", "Weekly supply: stocks and refinery inputs")}{link("barrel", "The barrel and the crack")}</ul>
        <p className="me-note">Fuels opens with a bar that leads back to this event, on version {view.version}.</p></section>
      <section data-aside="before-after"><p className="me-kicker">Proposed connection · not built</p>
        <h2>Before and after</h2>
        <p className="me-note">A later track can read what the stored series showed before this event's anchor and after it. It
          would attach here, to two things the event already holds.</p>
        <div className="me-slot" data-slot="">
          <p className="me-label">Anchor</p>
          <p data-slot-anchor="">{slot.title === null ? `The anchor report ${CANNOT}.` : slot.title}
            {slot.published !== null && <> · {slot.published}</>}</p>
          <p className="me-label">Series it would read</p>
          <p data-slot-series="">{slot.series.join(" · ")}</p></div>
        <p className="me-note">Nothing here compares before with after, and no figure is shown.</p></section>
      <section data-aside="chain"><h2>Chain</h2>
        <p><Link to={chainPath(view)} data-chain="">Open the chain ›</Link></p>
        <p className="me-note">Chain version {view.links.chain.version}.</p></section>
      <section data-aside="versions"><h2>Versions</h2>
        <ul className="me-links" data-versions="">{versionLinks(view).map((one) => <li key={one.version}>
          {one.current ? <span data-version-current="">{one.text} (this page)</span>
            : <Link to={one.href} data-version-link={one.version}>{one.text} ›</Link>}</li>)}</ul></section>
    </aside>
  );
}
