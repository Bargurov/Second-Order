// The refused phrases and the strings of one Israel view that the words check covers: shared by tests/israel.test.ts (the four
// SYNTHETIC fixtures) and by the private test over the committed authored case (tests/test_israel_content_private.py). It holds
// no private text and imports no private file; it is a helper, not a test.
import type { IsraelView } from "../src/israel.ts";
import {
  arithmeticLine, decompositionHeading, decompositionNote, decompositionRows, fxStripNote, fxSubLine, nextReleaseLine, permissionLine, ratioLine,
  sourceRows, tileLines, uncertainties,
} from "../src/israelText.ts";

export const REFUSED = /caused|because of|due to|drove|driven by|led to|\bwill\b|expect|forecast|impact of|official rate/i;

/** Every string one view shows or carries as authored words; estimates[].quote is exempt (it is checked for being verbatim). */
export function wordsOf(read: IsraelView): string[] {
  const strings: string[] = [];
  for (const tile of tileLines(read)) strings.push(tile.label, tile.figure, tile.sub, tile.note ?? "", ...tile.meta,
    ...tile.dates.map((date) => date.text));
  for (const row of sourceRows(read)) strings.push(...Object.values(row).filter((part): part is string => typeof part === "string"));
  strings.push(nextReleaseLine(read.next_cbs_release), ratioLine(read.case) ?? "", decompositionHeading(read.case.latest),
    decompositionNote(read.case.latest) ?? "", permissionLine(read.fx), ...decompositionRows(read.case.latest).map((row) => row.label),
    fxStripNote(read) ?? "", fxSubLine(read) ?? "", ...uncertainties(read).flatMap((item) => [item.title, item.text]),
    ...read.faults.map((fault) => fault.text));
  if (read.content !== null) {
    strings.push(arithmeticLine(read.content, read.case.latest) ?? "", read.content.arithmetic.text, read.content.rule.text,
      read.content.rule.later, ...read.content.hypotheses.flatMap((one) => [one.title, one.statement, one.consistent,
        one.contradicting, one.needs]),
      ...read.content.estimates.flatMap((one) => [one.publisher, one.document, one.locator, one.sample, one.method, one.horizon]));
  }
  return strings;
}
