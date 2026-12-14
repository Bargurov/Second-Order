import { receiptTime } from "./dataHubReplay.ts";
import type { ManualEventView, MeasuredLine, MemberView } from "./manualEvent.ts";
import type { EventFollowView } from "./eventFollowUp.ts";

export function caseQuery(search: string) {
  const params = new URLSearchParams(search);
  if (params.get("case") !== "1" || params.size !== (params.has("from") ? 3 : 2)) return null;
  const version = params.get("version") ?? "";
  const from = params.get("from") ?? String(Number(version) - 1);
  if (!/^[1-9]\d{0,3}$/.test(version)) return null;
  if (version === "1" && !params.has("from")) return { version: 1, from: null };
  if (!/^[1-9]\d{0,3}$/.test(from) || Number(from) >= Number(version)) return null;
  return { version: Number(version), from: Number(from) };
}

export const dossierPath = (id: string, version: number, from?: number) =>
  `/events/event/${encodeURIComponent(id)}?case=1&version=${version}${from ? "&from=" + from : ""}`;

export function consistent(now: ManualEventView, old: ManualEventView, from: number) {
  return old.id === now.id && old.version === from && from < now.version && now.sha256 !== old.sha256
    && old.latest === now.latest && now.published_on === now.versions[now.version - 1]?.published_on
    && old.published_on === now.versions[from - 1]?.published_on
    && now.versions.every((v, i) => v.version === old.versions[i]?.version
      && v.published_on === old.versions[i].published_on && v.reviewed_on === old.versions[i].reviewed_on);
}

// The Data Hub and the dossier share UTC keys with microsecond precision.
export function heldBy(at: string | null, cutoff: string) {
  if (!cutoff) return true;
  const a = receiptTime(at ?? ""), b = receiptTime(cutoff);
  return a !== null && b !== null && a <= b;
}

export function memberReceipt(m: MemberView) {
  if (m.version === 1) return m.first_seen_at;
  if (!Number.isInteger(m.version) || !m.version || m.version < 2) return null;
  return m.updated_at;
}

export function receipts(view: ManualEventView) {
  const cited = sourceTest(view, "");
  const times = new Map<string, string>();
  for (const t of [...view.measured.filter(readable).map(m => m.retrieved_at),
    ...[...cited.reported, ...cited.explanations].flatMap(x => x.found.map(y => memberReceipt(y.member)))]) {
    const stamp = receiptTime(t ?? "");
    if (stamp !== null && t) times.set(stamp, t);
  }
  return [...times.entries()].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0).map(([, t]) => t);
}

function decimal(raw: string) {
  const [whole, fraction = ""] = raw.split(".");
  const normal = whole.replace(/^(-?)0+(?=\d)/, "$1") + "." + fraction.replace(/0+$/, "");
  return normal === "-0." ? "0." : normal;
}

export function readable(line: MeasuredLine) {
  const instant = Date.parse(line.observed + "T00:00:00Z");
  return line.state === "verified" && line.value !== null && line.shown !== null && !!line.unit
    && /^-?\d+(?:\.\d+)?$/.test(line.value) && Number.isFinite(instant)
    && new Date(instant).toISOString().slice(0, 10) === line.observed;
}

function difference(now: MeasuredLine | null, old: MeasuredLine | null, comparing: boolean) {
  if ((now && !readable(now)) || (old && !readable(old))) return "Cannot compare";
  if (!comparing) return "Selected version";
  if (!now) return "No longer cited";
  if (!old) return "Added citation";
  if (now.unit !== old.unit) return "Cannot compare";
  if (now.observed > old.observed) return "New observation";
  if (now.observed < old.observed) return "Earlier observation";
  if (decimal(now.value!) !== decimal(old.value!)) {
    return now.snapshot === old.snapshot ? "Cannot compare" : "Corrected value";
  }
  return now.snapshot !== old.snapshot ? "Same figure · new snapshot" : "Unchanged";
}

// Ambiguous series are withheld as a group. Never choose a convenient pairing by position.
export function compareEvidence(current: MeasuredLine[], previous: MeasuredLine[] | null, cutoff = "", omit = "") {
  const key = (m: MeasuredLine) => m.kind + ":" + m.series;
  const keys = new Set([...current, ...(previous ?? [])].map(key));
  return [...keys].map(id => {
    const a = current.filter(x => key(x) === id);
    const b = previous?.filter(x => key(x) === id) ?? [];
    const now = a.length === 1 ? a[0] : null;
    const old = b.length === 1 ? b[0] : null;
    const ambiguous = a.length > 1 || b.length > 1;
    const hide = (m: MeasuredLine | null) => !!m && (m.snapshot === omit || !heldBy(m.retrieved_at, cutoff));
    const status = ambiguous ? "Cannot compare" : hide(now) || hide(old) ? "Excluded" : difference(now, old, previous !== null);
    return { id, now: hide(now) ? null : now, old: hide(old) ? null : old, status, ambiguous,
      hideNow: hide(now), hideOld: hide(old) };
  });
}

type Evidence = { state: string; member: string; quote: string };
export function sourceTest(view: ManualEventView, removed: string, cutoff = "") {
  const files = new Map<string, MemberView>();
  function locate(line: Evidence) {
    const members = view.members.filter(m => m.ref === line.member);
    if (members.length !== 1 || members[0].state !== "verified" || line.state !== "verified") return null;
    const member = members[0];
    if (!/^[a-f0-9]{64}$/.test(member.content_sha256)) return null;
    return { member, quote: line.quote };
  }
  let affected = 0;
  function assess(lines: Evidence[], direct: boolean) {
    const present = lines.map(locate).filter(x => x !== null);
    const held = present.filter(x => heldBy(memberReceipt(x.member), cutoff));
    for (const x of held) files.set(x.member.content_sha256, x.member);
    const found = held.filter(x => x.member.content_sha256 !== removed);
    const hit = held.length !== found.length;
    if (hit) affected++;
    const status = lines.length === 0 ? "Hypothesis" : found.length === lines.length ? (direct ? "Located" : "Attributed")
      : found.length ? "Partial" : present.length !== lines.length ? "Unverified" : hit ? "Removed" : "Outside cutoff";
    return { found, status };
  }
  const reported = view.reported.map(line => ({ ...assess([line], true), period: line.period }));
  const explanations = view.explanations.map(line => ({ ...assess(line.stated_by, false), text: line.text }));
  return { reported, explanations, affected, sources: [...files.values()] };
}

export function trackingFor(view: ManualEventView, follow: EventFollowView) {
  if (follow.id !== view.id || follow.ledger.state !== "valid" || follow.event_problem !== null
    || !follow.event || follow.event.version !== view.latest
    || (view.version === view.latest && follow.event.sha256 !== view.sha256)) return null;
  return follow.records.filter(line => line.about.id === view.id && line.basis.event.id === view.id
    && [line.basis.event, line.named].every(pin => pin.version === view.version && pin.sha256 === view.sha256))
    .sort((a, b) => b.sequence - a.sequence);
}
