/** The owner's text as the server stores it: Python's `str.strip()` (event_chain_text.owner_text), which is not
 * JavaScript's `trim()`. Python strips U+001C to U+001F and U+0085 and keeps U+FEFF; JavaScript is the other way
 * round. A saved record is recognised by comparing its stored words with what was sent after this one rule, so a
 * text with such a character at either end is never read as not saved. The characters are Python's `str.isspace`. */
const PYTHON_SPACE = "\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000";
const ENDS = new RegExp(`^[${PYTHON_SPACE}]+|[${PYTHON_SPACE}]+$`, "g");

export const serverTrim = (value: string): string => value.replace(ENDS, "");
