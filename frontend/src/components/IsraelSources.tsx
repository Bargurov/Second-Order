import { NOT_CONNECTED, creditLines, creditNote, sourceRows, uncertainties, WORDS } from "../israelText";
import type { IsraelView } from "../israel";
import { ScopeBadge } from "./IsraelFigures";

export function IsraelUncertainties({ view }: { view: IsraelView }) {
  return (
    <section className="il-section" aria-labelledby="il-unc">
      <h2 id="il-unc">{WORDS.uncertaintiesHeading}</h2>
      <ol className="il-unc">
        {uncertainties(view).map((item) => <li key={item.title}><b>{item.title}.</b> {item.text}</li>)}
      </ol>
    </section>
  );
}

export function IsraelSources({ view }: { view: IsraelView }) {
  const credits = creditLines(view);
  const note = creditNote(view);
  return (
    <section className="il-section" aria-labelledby="il-sources">
      <h2 id="il-sources">{WORDS.sourcesHeading}</h2>
      <div className="il-scroll">
        <table className="il-src-table">
          <thead><tr>{WORDS.columns.map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>
          <tbody>
            {sourceRows(view).map((row) => (
              <tr key={row.key}>
                <td><b>{row.series}</b> {row.name}</td>
                <td>{row.lastRequest}</td>
                <td>{row.schedule}</td>
                <td>{row.terms}{row.scope === null ? null : <> <ScopeBadge>{row.scope}</ScopeBadge></>}</td>
                <td><code>{row.refresh}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {note === null ? null : <p className="il-sub" data-testid="israel-credit-note">{note}</p>}
      {credits.map((line) => (
        <p className="il-credit" dir="rtl" lang="he" key={line.key}>
          {line.before}<a href={line.infoUrl}>{line.info}</a>{line.middle}<a href={line.licenceUrl}>{line.licence}</a>.
        </p>
      ))}
    </section>
  );
}

export function IsraelNotConnected() {
  return (
    <section className="il-section" aria-labelledby="il-later">
      <h2 id="il-later">{WORDS.notConnectedHeading}</h2>
      <ul className="il-later">
        {NOT_CONNECTED.map((row) => (
          <li key={row.title}>
            <b>{row.title}</b> · {row.publisher} · <code>{row.identifiers.join(", ")}</code> · {row.note} · <span className="il-mono">{row.status}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
