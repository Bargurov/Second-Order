import { useEffect } from "react";
import { useLoad, type Loaded } from "../api";
import { Skeleton } from "../components/Chrome";
import { IsraelOverview } from "../components/IsraelOverview";
import { readIsrael, type IsraelView } from "../israel";
import { WORDS } from "../israelText";

async function loadIsrael(signal: AbortSignal): Promise<Loaded<IsraelView>> {
  try {
    const response = await fetch("/api/israel", { signal, headers: { Accept: "application/json" } });
    if (!response.ok) return { state: "error", message: `The local server returned HTTP ${response.status}.` };
    return { state: "ready", data: readIsrael(await response.json()) };
  } catch (error) {
    if (signal.aborted) throw error;
    return { state: "error", message: "The Israel overview could not be read." };
  }
}

export default function IsraelPage() {
  const [loaded, retry] = useLoad(loadIsrael, "israel");
  useEffect(() => { document.title = `${WORDS.title} · Second Order`; }, []);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") {
    return (
      <section className="state-panel" role="alert">
        <h1>{WORDS.title}</h1>
        <p>{loaded.message}</p>
        <button type="button" onClick={retry}>Try again</button>
      </section>
    );
  }
  return <IsraelOverview view={loaded.data} />;
}
