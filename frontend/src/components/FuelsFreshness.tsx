import { useEffect, useRef, useState } from "react";
import type { FuelsView } from "../fuels";
import { COPIED_MS, COPY_TEXT, freshnessLine, REFRESH_COMMAND, staleNotice } from "../fuelsFreshness";

/** Select an element's text, so the reader can copy it when the page cannot. */
function selectText(element: HTMLElement | null) {
  const selection = window.getSelection();
  if (!element || !selection) return;
  const range = document.createRange();
  range.selectNodeContents(element);
  selection.removeAllRanges();
  selection.addRange(range);
}

/** The command and one button that copies it. "Copied" shows for about two seconds and is announced through a polite
 * live region; without a clipboard, or when writing to it fails, the command is selected and the page says to copy it.
 * It writes to the clipboard only on the click and requests nothing. A round waiting for its figure reuses it. */
export function CopyCommand({ command = REFRESH_COMMAND }: { command?: string }) {
  const [state, setState] = useState<"idle" | "copied" | "manual">("idle");
  const code = useRef<HTMLElement>(null);
  useEffect(() => {
    if (state !== "copied") return;
    const timer = window.setTimeout(() => setState("idle"), COPIED_MS);
    return () => window.clearTimeout(timer);
  }, [state]);
  const copy = async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("no clipboard");
      await navigator.clipboard.writeText(command);
      setState("copied");
    } catch {
      selectText(code.current);
      setState("manual");
    }
  };
  return (
    <>
      <div className="fu-stale-command">
        <pre><code ref={code}>{command}</code></pre>
        <button type="button" className="fu-copy" onClick={copy}>
          {state === "copied" ? COPY_TEXT.copied : COPY_TEXT.button}</button>
      </div>
      <p className={`fu-copy-status${state === "copied" ? " visually-hidden" : ""}`} role="status" aria-live="polite">
        {state === "copied" ? COPY_TEXT.copied : state === "manual" ? COPY_TEXT.manual : ""}</p>
    </>
  );
}

/** The freshness line at the top of the barrel card: the prices' observation date and the retrieval day, two separate
 * dates; from a week after the retrieval, a quiet notice that the page shows saved prices, with the refresh command.
 * Computed here from the reply and the page clock, for display only; it never fetches anything. No snapshot, no line:
 * the page's missing panel names the command. */
export function FuelsFreshness({ view }: { view: FuelsView }) {
  const [now] = useState(() => new Date());
  const line = freshnessLine(view, now);
  if (!line) return null;
  const notice = line.state === "due" ? staleNotice(line.retrieved.at, line.days) : null;
  return (
    <>
      <p className="fu-freshness" data-freshness={line.state}>
        {line.observed ? <>{line.lead} <time dateTime={line.observed.date}>{line.observed.text}</time></> : line.lead}
        {" · retrieved "}<time dateTime={line.retrieved.at}>{line.retrieved.text}</time>
      </p>
      {notice && (
        <div className="fu-stale" role="note" data-freshness="notice">
          <p><strong>{notice.head}</strong> {notice.body}</p>
          <CopyCommand />
        </div>
      )}
    </>
  );
}
