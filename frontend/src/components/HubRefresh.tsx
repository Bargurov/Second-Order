import { useEffect, useState } from "react";
import type { RefreshCommand } from "../dataHub";
import { commandFor } from "../dataHubShow";
import "../dataHub.css";

const COPY_MS = 2000;

/** One command and a Copy button. The button writes to the clipboard on the click; nothing here runs the command or
 * starts a request. */
const PLACEHOLDER = /(<[^<>\s][^<>]*>|WEEK=VALUE)/;

function Command({ entry, sourceId }: { entry: RefreshCommand; sourceId: string }) {
  const command = commandFor(entry.command, sourceId);
  const parts = command.split(PLACEHOLDER);
  const open = parts.length > 1;
  const [state, setState] = useState<"idle" | "copied" | "manual">("idle");
  useEffect(() => {
    if (state !== "copied") return undefined;
    const timer = window.setTimeout(() => setState("idle"), COPY_MS);
    return () => window.clearTimeout(timer);
  }, [state]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(command);
      setState("copied");
    } catch {
      setState("manual");
    }
  };
  return (
    <div className="dh-refresh" data-refresh="command">
      <div className="dh-cmd"><code>{parts.map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))}</code>
        <button type="button" onClick={copy}>{state === "copied" ? "Copied" : "Copy"}</button></div>
      {open && <p className="dh-fill" data-fill="parts">Fill in the marked parts before running.</p>}
      <p className="dh-status" role="status" aria-live="polite">{state === "manual" ? "Select the command and copy it by hand." : ""}</p>
      <dl className="dh-eff">
        <dt>Requests</dt><dd>{entry.requests}</dd>
        <dt>Writes</dt><dd>{entry.writes}</dd>
        <dt>Then changes</dt><dd>{entry.then_changes}</dd>
        <dt>Key</dt><dd>{entry.key}</dd>
        <dt>Cost</dt><dd>{entry.cost}</dd>
      </dl>
    </div>
  );
}

/** The commands the owner runs to refresh this series. There is no run button. */
export function HubRefresh({ refresh, sourceId }: { refresh: RefreshCommand[]; sourceId: string }) {
  return (
    <section className="dh-side" aria-labelledby="dh-refresh-title">
      <h2 id="dh-refresh-title">Refresh, run by you</h2>
      {refresh.length === 0
        ? <p className="dh-note">Nothing is offered to refresh this series.</p>
        : refresh.map((entry) => <Command key={entry.command} entry={entry} sourceId={sourceId} />)}
    </section>
  );
}
