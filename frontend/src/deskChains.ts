// The Desk's general chains (desk-view-0.3), read fail-closed: a followed entry's thread carries its chain (its title,
// page and the server's own lines, which include dynamic counts) and an entry carries the chain mark. The reader and
// its refusal live here so desk.ts stays small; desk.ts imports Refused and need from this file.
import { serverTrim } from "./serverText.ts";

export class Refused extends Error {}

export function need(ok: unknown, where: string, rule: string): asserts ok {
  if (!ok) throw new Refused(`${where}: ${rule}`);
}

export type DeskChain = { id: string; title: string; path: string; lines: string[] };

const CHAIN_ID = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const KEYS = ["id", "title", "path", "lines"] as const;
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;

/** A thread's chain, or null when its entry starts none; lines are the server's own trimmed, non-empty sentences. */
export function deskChainOf(value: unknown, where: string): DeskChain | null {
  if (value === null) return null;
  need(typeof value === "object" && !Array.isArray(value) && Object.keys(value as object).length === KEYS.length
    && KEYS.every((key) => Object.hasOwn(value as object, key)), where, "does not have exactly the expected fields");
  const chain = value as Record<string, unknown>;
  need(typeof chain.id === "string" && CHAIN_ID.test(chain.id), `${where}.id`, "is not a chain id");
  need(isText(chain.title), `${where}.title`, "is not a title");
  need(chain.path === `/events/chains/${chain.id}`, `${where}.path`, "is not the page of its chain");
  need(Array.isArray(chain.lines) && chain.lines.every((line) => isText(line) && serverTrim(line) === line),
    `${where}.lines`, "is not a list of lines");
  return chain as unknown as DeskChain;
}

/** Whether an entry starts a general chain. */
export function eventChainMark(value: unknown, where: string): boolean {
  need(typeof value === "boolean", where, "is not true or false");
  return value;
}

/** The marks a thread row shows for its chain: the server's lines, as they are. */
export const chainMarks = (chain: DeskChain): string[] => chain.lines;

/** The Chain link on a thread row. */
export const chainLink = (chain: DeskChain): { label: string; to: string } => ({ label: "Chain", to: chain.path });
