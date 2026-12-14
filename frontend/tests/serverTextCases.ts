// The characters at which JavaScript's trim() and the server's str.strip() differ, and the words the server stores for
// a text that has one at an end (second_order/event_chain_text.owner_text strips with Python's str.strip()).
export const WORDS = "TEST VALUE, not the owner's view: a closing with an invisible character at its end.";
export const PYTHON_ONLY = ["\u001c", "\u001d", "\u001e", "\u001f", "\u0085"]; // Python strips them, JavaScript keeps them
export const JAVASCRIPT_ONLY = ["\ufeff"]; // JavaScript strips it, Python keeps it

/** [the text the page sends, the words the server stores] for each character at the start, the end and both. */
export function atEnds(): [string, string][] {
  const found: [string, string][] = [];
  for (const mark of PYTHON_ONLY) {
    for (const sent of [mark + WORDS, WORDS + mark, mark + WORDS + mark, `${mark} ${WORDS} ${mark}`]) {
      found.push([sent, WORDS]);
    }
  }
  for (const mark of JAVASCRIPT_ONLY) {
    for (const sent of [mark + WORDS, WORDS + mark, mark + WORDS + mark]) found.push([sent, sent]);
  }
  return found;
}
