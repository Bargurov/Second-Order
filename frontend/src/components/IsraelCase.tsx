import type { ReactNode } from "react";
import { caseSeries, shortMonth, type CaseContent, type IsraelView } from "../israel";
import { arithmeticLine, decompositionHeading, decompositionNote, decompositionRows, definitionLine, notesLine, ratioLine, WORDS }
  from "../israelText";
import { formatDay } from "../format";
import { IsraelChart, ScopeBadge } from "./IsraelFigures";

function Card({ tag, kind, children }: { tag: string; kind: string; children: ReactNode }) {
  return <div className="il-card"><div className="il-tag">{tag} <span>· {kind}</span></div>{children}</div>;
}

function Cards({ content, view }: { content: CaseContent | null; view: IsraelView }) {
  if (content === null) return <p className="il-sub" data-testid="israel-notes-missing">{notesLine(view)}</p>;
  const arithmetic = arithmeticLine(content, view.case.latest);
  const { rule } = content;
  return (
    <div className="il-cards">
      <Card tag={WORDS.arithmeticTag} kind={WORDS.arithmeticKind}>
        <p>{arithmetic ?? WORDS.noChange}</p>
      </Card>
      <Card tag={WORDS.ruleTag} kind={WORDS.ruleKind}>
        <p>{rule.text}</p>
        <span className="il-src"><bdi dir="rtl">{rule.order}</bdi> · <a href={rule.url}>the ministry's monthly notice</a> · read {formatDay(rule.read_on)}. {rule.later}</span>
      </Card>
      <Card tag={WORDS.estimatesTag} kind={WORDS.estimatesKind}>
        <ul>
          {content.estimates.map((one) => (
            <li key={one.url + one.locator}>
              “{one.quote}”
              <span className="il-src">{one.publisher}, <a href={one.url}>{one.document}</a>, {one.locator} · {WORDS.sample}: {one.sample} ·
                {" "}{WORDS.method}: {one.method} · {WORDS.horizon}: {one.horizon} · read {formatDay(one.read_on)}</span>
            </li>
          ))}
        </ul>
        <p>{WORDS.estimatesNote}</p>
      </Card>
      <Card tag={WORDS.hypothesesTag} kind={WORDS.hypothesesKind}>
        <ul>
          {content.hypotheses.map((one) => (
            <li key={one.id}>
              <b>{one.title}.</b> {one.statement}
              <span className="il-src">{WORDS.consistent}: {one.consistent} {WORDS.contradicting}: {one.contradicting} {WORDS.needs}: {one.needs}</span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

export function IsraelCase({ view }: { view: IsraelView }) {
  const one = view.case;
  const rows = decompositionRows(one.latest);
  const note = decompositionNote(one.latest);
  const ratio = ratioLine(one);
  const skipped = one.months.filter((month) => month.state === "not_computed");
  const widest = Math.max(1, ...rows.filter((row) => row.kind === "part").map((row) => row.size));
  return (
    <section className="il-section" aria-labelledby="il-case">
      <h2 id="il-case">{WORDS.caseHeading}</h2>
      <p className="il-sub">{WORDS.caseSub}</p>
      {one.state === "computed" ? <p className="il-sub"><ScopeBadge>{WORDS.caseScope}</ScopeBadge></p> : null}
      {one.state === "not_computed" ? (
        <p className="il-sub" data-testid="israel-case-reason">{WORDS.notComputed} {one.reason}</p>
      ) : (
        <div className="il-case-top">
          <div>
            <figure className="il-figure">
              <figcaption>{WORDS.indexedTitle} <small>· {shortMonth(one.indexed?.months[0] ?? "")} {WORDS.indexedFrom} · {WORDS.indexedDefinition} · {WORDS.computedHere}</small></figcaption>
              <IsraelChart title={WORDS.indexedTitle} axis={WORDS.caseAxis} series={caseSeries(one)} />
            </figure>
            {ratio === null ? null : <p className="il-next">{ratio}</p>}
          </div>
          <div className="il-decomp">
            <div className="il-mono">{decompositionHeading(one.latest)}</div>
            {rows.length === 0 ? <p className="il-foot">{WORDS.noChange}</p> : (
              <table>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.key} className={row.kind === "total" ? "il-total" : "il-part"}>
                      <td>{row.label}</td>
                      <td className="il-n">{row.value}{row.kind === "part"
                        ? <span className="il-bar" style={{ width: `${Math.round((row.size / widest) * 44)}px` }} /> : null}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {note === null ? null : <p className="il-foot">{note}</p>}
            {one.cut_off === null ? null : <p className="il-foot">{WORDS.cutOff} {formatDay(one.cut_off)}.</p>}
          </div>
        </div>
      )}
      <p className="il-foot">{definitionLine()}</p>
      {skipped.length === 0 ? null : (
        <details className="il-skipped">
          <summary>{WORDS.monthsNotComputed} ({skipped.length})</summary>
          <ul>{skipped.map((month) => <li key={month.month}>{shortMonth(month.month)}: {month.reason}</li>)}</ul>
        </details>
      )}
      <Cards content={view.content} view={view} />
    </section>
  );
}
