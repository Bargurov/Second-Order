// What a chain save says about itself, under its button: a refusal or an unconfirmed outcome in words, and, when the
// outcome is not confirmed, the one offer that repeats the check and never the save.
import type { SavePhase } from "./settledSave";

export function ChainSaveStatus({ phase, message, onCheck, kind }: { phase: SavePhase; message: string | null;
  onCheck: () => void; kind: "review" | "reading" }) {
  if (phase === "saved") return <p className="ch-message" role="status" data-save-state="saved">Saved.</p>;
  if (phase === "sending" || phase === "settling") {
    return <p className="ch-message" role="status" data-save-state={phase}>{phase === "sending" ? "Saving…" : "Checking the saved records…"}</p>;
  }
  if (message === null) return null;
  return (
    <div className={`ch-message${phase === "unknown" ? " is-unconfirmed" : ""}`} role="alert" data-save-state={phase}
         data-save-kind={kind}>
      <p>{message}</p>
      {phase === "unknown" && <p>The outcome is not confirmed, and nothing is sent again automatically.{" "}
        <button type="button" className="desk-button" data-check-again="" onClick={onCheck}>Check again</button></p>}
    </div>
  );
}
