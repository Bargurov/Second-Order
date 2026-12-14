import type { AluminumView } from "../aluminum";
import { KIND_WORDS, listView, quoteView, sourceMeta, usesSources, usesSum, useItems } from "../aluminumPage";
import { Fold, Quote, RecordBody, WithheldWhy } from "./AluminumBits";

/** The body of the "Uses and substitution" fold, which stands at the end of "What drives demand" (spec 6.6): the seven
 * US shares as a bulleted list under their basis and the place the records read them ("Basis not stated in the
 * source"), with no tonnes per use; then the sum from its record, and the two substitution sentences in USGS's
 * words. */
export function UsesBody({ view }: { view: AluminumView }) {
  const u = view.page.uses;
  const sum = usesSum(view);
  return (
    <>
      <p className="al-basis">
        {u.basis}
        <span className="al-basis-source" data-source="">{usesSources(view).join(" · ")}</span>
      </p>
      <p className="al-basis-note">{u.basis_note} <span>· {u.basis_detail}</span></p>
      <ul className="al-uses" data-uses="">
        {useItems(view).map((item) => (
          <li key={item.id} data-record={item.id}>
            <b>{item.name}</b>, {item.figure ?? <WithheldWhy reasons={[item.reason ?? ""]} />}
            <span className="al-id">{item.id}</span>
          </li>
        ))}
      </ul>
      <p className="al-after">
        {sum.text ?? <WithheldWhy reasons={sum.reasons} />} {u.after}
      </p>
      <h3 className="al-subhead">{u.substitution_title}</h3>
      {u.substitution.map((id) => <Quote key={id} quote={quoteView(id, view)} />)}
      <p className="al-after">{u.substitution_after}</p>
    </>
  );
}

/** The five kinds, then every source with its publisher, date, terms and its state on this read. */
function Method({ view }: { view: AluminumView }) {
  return (
    <>
      <dl className="al-kinds">
        {KIND_WORDS.map(([letter, word]) => (
          <div key={letter}><dt><span className="al-kind" data-kind={letter}>{letter}</span></dt><dd>{word}</dd></div>))}
      </dl>
      <ul className="al-sources">
        {view.sources.map((source) => (
          <li key={source.id} data-source-id={source.id} data-state={source.state}>
            <p className="al-line"><b>{source.title}</b></p>
            <p className="al-src">{sourceMeta(source)}</p>
            <p className="al-after">{source.terms}</p>
            <p className="al-after">{source.detail}</p>
          </li>
        ))}
      </ul>
    </>
  );
}

/**
 * The folds under "What drives demand", closed on arrival and rendered only while open: Companies by stage, What users'
 * filings say, and Method, kinds and sources. "Uses and substitution" stands inside the block (UsesBody).
 */
export function LowerFolds({ view }: { view: AluminumView }) {
  return (
    <div className="al-lower">
      {view.page.lower.map((item) => (
        <Fold key={item.id} id={item.id} title={item.title} teaser={item.teaser}>
          {item.records.map((id) => <div key={id} className="al-item"><RecordBody row={listView([id], view)} /></div>)}
          {item.id === "method" && <Method view={view} />}
        </Fold>
      ))}
    </div>
  );
}
