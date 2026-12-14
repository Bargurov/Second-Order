// The shapes of the Data Hub's two replies (/api/data, /api/data/series/<id>; data-hub-view-0.1,
// second_order/data_hub_view.py). They are produced only by the fail-closed reader in dataHub.ts.
export const CONDITIONS = ["unverifiable", "never_requested", "refused", "outside_window", "missing_in_comparable",
  "not_listed", "provider_null", "null_to_value", "value_to_null", "revised", "held"] as const;
export const USE_CLASSES = ["context", "showcase", "research", "neither"] as const;
export const CITATION_KINDS = ["manual_event", "round", "round_note", "freeze_binding", "evaluation",
  "unreadable"] as const;

export type Condition = (typeof CONDITIONS)[number];
export type UseClass = (typeof USE_CLASSES)[number];
export type CitationKind = (typeof CITATION_KINDS)[number];

export interface Refusal { refused: true; where: string }
export interface UseClassEntry { class: UseClass; basis: string }

export interface Quality {
  missing: number; latest_missing: string | null; revised: number; latest_revised: string | null;
  last_value: string | null; limit_days: number | null; stale: boolean | null;
}
export interface OverviewSeries {
  quality?: Quality | null;
  hub_id: string; source_id: string; label: string; unit: string; frequency: string; first: string | null;
  last: string | null; newest_retrieved_at: string | null; vintages: number; state: string; sentence: string;
}
export interface Family {
  id: string; title: string; use_classes: UseClassEntry[]; restriction: string | null; terms_ref: string;
  problem: string | null; desk_family_empty: boolean | null; desk_family_note: string | null;
  series: OverviewSeries[];
}
export interface Overview {
  view_version: string; catalog: { version: string; sha256: string } | null; read_at: string; families: Family[];
  problems: string[];
}

export interface VintageView {
  vintage_id: string; kind: string; source: string | null; label: string; window: [string, string] | null;
  state: string; problem: string | null; record_changed: boolean; terms_changed: boolean; count: number | null;
  published: string | null;
  published_basis: string | null; server_last_modified: string | null; provider_prepared: string | null;
  retrieved_at: string; server_last_modified_note: string | null; provider_prepared_note: string | null;
}
/** A timeline row: a refused or unverifiable vintage carries its own stored problem; a stored or restricted one null. */
export interface TimelineEntry extends Omit<VintageView, "count"> { count?: number }
export interface Header {
  hub_id: string; source_id: string; observable_id: string | null; label: string; unit: string; frequency: string;
  family_id: string; family_title: string; state: string; sentence: string; problem: string | null;
  refusal: { vintage_id: string; retrieved_at: string; problem: string; record_changed: boolean } | null;
  /** The reader's own count of requests (CBS: the view's attempts); null where the vintages are the retrievals. */
  requests: number | null;
  first: string | null; last: string | null; count: number; nulls: number | null; newest_retrieved_at: string | null;
  vintages: number;
}
export const OBSERVATION_BASES = ["selected_vintage", "newest_version_per_period"] as const;
export type ObservationsBasis = (typeof OBSERVATION_BASES)[number];
export interface Observation { period: string; value: string | null }
export interface Revisions {
  older: string; newer: string; common: number; changed: unknown[][]; null_to_value: unknown[][];
  value_to_null: unknown[][]; only_newer: string[]; only_older: string[];
}
export interface PeriodItem { period: string | null; condition: Condition; detail: Record<string, unknown> | null }
export interface Periods { counts: Record<Condition, number>; items: PeriodItem[] }
export interface RefreshCommand {
  command: string; cost: string; key: string; requests: string; then_changes: string; writes: string;
}
export interface Citation {
  kind: CitationKind; record: string; note: string | null; version: string | null; vintage_id: string | null;
}
export interface SeriesPage {
  next_release?: Omit<import("./israel.ts").Next, "kind"> | null;
  view_version: string; hub_id: string; header: Header; about: { file: string; key: string; label: string };
  use_classes: UseClassEntry[]; restriction: string | null; vintages: VintageView[]; selected: VintageView | null;
  observations: Observation[]; observations_basis: ObservationsBasis; compared_observations: Observation[];
  first_held: Record<string, string>; timeline: TimelineEntry[];
  revisions: Revisions | null; periods: Periods | null; refresh: RefreshCommand[]; uses: string[];
  plumbing: string[]; citations: Citation[];
}
