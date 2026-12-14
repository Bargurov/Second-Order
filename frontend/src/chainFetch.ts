// The three reads of the general chains: the Chains index, one chain's view and the event page's chain block. Each is one
// GET, shown only after its fail-closed reader (chains.ts) has accepted it; a reply the reader refuses is an error that
// names the place and rule, never a served value. Reading requests nothing else and writes nothing.
import type { Loaded } from "./api.ts";
import { parseChain, parseEntryChains, parseIndex, Refused, type ChainIndex, type ChainView, type EntryChains }
  from "./chains.ts";

const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

const detailOf = (body: unknown): string | null =>
  typeof body === "object" && body !== null && typeof (body as { detail?: unknown }).detail === "string"
    ? (body as { detail: string }).detail : null;

async function read<T>(url: string, parse: (body: unknown) => T, signal?: AbortSignal): Promise<Loaded<T>> {
  let response: Response;
  try {
    response = await fetch(url, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = detailOf(body) ?? `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  try {
    return { state: "ready", data: parse(body) };
  } catch (error) {
    if (error instanceof Refused) return { state: "error", message: `The reply could not be read by this page (${error.message}).` };
    throw error;
  }
}

export const fetchChains = (signal?: AbortSignal): Promise<Loaded<ChainIndex>> =>
  read("/api/chains", parseIndex, signal);
export const fetchChain = (id: string, signal?: AbortSignal): Promise<Loaded<ChainView>> =>
  read(`/api/chains/${encodeURIComponent(id)}`, parseChain, signal);
export const fetchEntryChains = (itemId: string, signal?: AbortSignal): Promise<Loaded<EntryChains>> =>
  read(`/api/events/inbox/${encodeURIComponent(itemId)}/chains`, (body) => {
    const found = parseEntryChains(body);
    if (found.item_id !== itemId) throw new Refused("item_id: is not the entry this page asked about");
    return found;
  }, signal);
