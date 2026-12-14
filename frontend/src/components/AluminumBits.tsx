import { useState, type ReactNode } from "react";
import { KIND_WORDS, WITHHELD, type QuoteView, type RowView } from "../aluminumPage";

const WORD = new Map(KIND_WORDS);

/**
 * A part closed until opened, as on the Metals page: what is hidden is not rendered, so a fold's records exist in the
 * page only while it is open.
 */
export function Fold({ id, title, teaser, children }: { id: string; title: string; teaser: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="mt-fold al-fold" data-fold={id} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>
        <span className="mt-fold-title">{title}</span>
        <span className="mt-fold-teaser">{teaser}</span>
      </summary>
      {open && <div className="mt-fold-body al-fold-body">{children}</div>}
    </details>
  );
}

/** A kind letter in its box; its word is read instead of the letter. */
export function Kind({ letter }: { letter: string }) {
  return <><span className="al-kind" data-kind={letter} title={WORD.get(letter)} aria-hidden="true">{letter}</span>
    <span className="visually-hidden">{WORD.get(letter)}: </span></>;
}

/** The five kinds in one line, under a detail and in the Method fold. */
export function KindLegend() {
  return <p className="al-legend">{KIND_WORDS.map(([letter, word]) => `${letter} ${word}`).join(" · ")}</p>;
}

/**
 * One row's words: its kind letters, the AI-draft, illustration or check label beside them, its words, then why it is
 * withheld, a mechanism's conditions, a calculation's formula, and the line of record ids and sources. A withheld row
 * shows "Withheld" here unless its figure column already does (`figureColumn`).
 */
export function RecordBody({ row, figureColumn = false }: { row: RowView; figureColumn?: boolean }) {
  return (
    <div className="al-body">
      <p className="al-line">
        {row.kinds.map((letter) => <Kind key={letter} letter={letter} />)}
        {row.labels.map((label) => <span key={label} className="al-label" data-label="">{label}</span>)}
        {!figureColumn && row.withheld && <span className="al-withheld-word">{WITHHELD}</span>}
        {row.text !== "" && <span className="al-text">{row.text}</span>}
      </p>
      {row.withheld && <p className="al-withheld" data-withheld="">{row.reasons.join(" ")}</p>}
      {row.conditions.length > 0 && (
        <ul className="al-conditions">{row.conditions.map((item) => <li key={item}>{item}</li>)}</ul>)}
      {row.formulas.map((formula) => <p key={formula} className="al-formula" data-formula="">{formula}</p>)}
      <p className="al-src" data-source="">{[...row.ids, ...row.sources].join(" · ")}</p>
    </div>
  );
}

/** "Withheld" and why, in the server's words; never a value. */
export function WithheldWhy({ reasons }: { reasons: string[] }) {
  return <><span className="al-withheld-word">{WITHHELD}</span>{" "}
    <span className="al-withheld" data-withheld="">{reasons.join(" ")}</span></>;
}

/** A sentence in the source's own words, with its record id and where it is read; the package's summary as plain text
 * when the source gives no verbatim words (R23: never in quotation marks); or Withheld and why ("Withheld" itself left
 * out when a detail row's figure column already says it, `figureColumn`). */
export function Quote({ quote, figureColumn = false }: { quote: QuoteView; figureColumn?: boolean }) {
  return (
    <figure className="al-quote" data-record={quote.id}>
      {quote.quote !== null ? <blockquote>“{quote.quote}”</blockquote>
        : quote.summary !== null ? <p className="al-text al-summary" data-summary="">{quote.summary}</p>
        : figureColumn ? <p className="al-withheld" data-withheld="">{quote.reason ?? ""}</p>
        : <p className="al-line"><WithheldWhy reasons={[quote.reason ?? ""]} /></p>}
      <figcaption className="al-src">{[quote.id, quote.source].filter((item) => item !== null).join(" · ")}</figcaption>
    </figure>
  );
}

/** A detail row shown in the source's own words: its kind letter and label, then the quote with its record id and the
 * place it is read from. */
export function QuoteBody({ row, quote }: { row: RowView; quote: QuoteView }) {
  return (
    <div className="al-body">
      <p className="al-line">
        {row.kinds.map((letter) => <Kind key={letter} letter={letter} />)}
        {row.labels.map((label) => <span key={label} className="al-label" data-label="">{label}</span>)}
      </p>
      <Quote quote={quote} figureColumn />
    </div>
  );
}
