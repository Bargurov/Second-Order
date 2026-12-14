## Immutable hypothesis

Event: headline, source URL, timezone-aware publication time.
Freeze: real frozen_at; replay also records simulated replay_as_of=published_at.
Class: prospective or replay. Usage: research or showcase. Manual story_id.
Engine: provider/model, prompt hash, schema version.
Map: event/channel/observable/explanatory nodes and acyclic edges.
Legs: 2–4 distinct observables, exactly one primary. Each specifies channel,
observable_id, direct/proxy link, expected up/down, one horizon (1/5/20),
falsifier text, rationale and a required headline_reports_move flag: whether the
headline already reports the measured move (no default; missing or null fails).
Falsifier text is explanatory in milestone 1; it is not automatically adjudicated.
The registry, not the model, owns measurement, units, benchmark and anchor policy.
A registry entry with a source is bound to exactly one provider series:
yield:ust2y_cmt and yield:ust10y_cmt are FRED DGS2 and DGS10 (H.15, source U.S.
Treasury); yield:ust2y_cmt_h15 and yield:ust10y_cmt_h15 are the Board's H.15 release
package series RIFLGFCY02_N.B and RIFLGFCY10_N.B (provider board-h15). Each consumer
of these bindings names its provider: the FRED import requests FRED's series only, the
model is offered FRED's IDs only (draft-prompt-5; another provider would need a new
prompt version), readiness reads a snapshot's own provider, and freeze and evaluation
refuse a leg whose provider differs from its baseline's or outcome's, or a hypothesis
that mixes providers. Entries without a source (yield:us2y, yield:us10y, index:dxy, ...) are
concept IDs: no provider supplies them, and they are never silently re-pointed to another
series. Two maturities of one yield curve are a lifecycle demonstration, not independent
evidence. The offline demo's FICTIONAL demonstration series, demo:rate (bp, yield_bp) and
demo:fx-index (%, return_pct), both measured from the next observation, are a separate table:
they resolve for measurement, but they are not registry entries (registry_ids), no provider
is bound to them (source_bound), and a hypothesis with usage=research cannot name them (the
schema refuses it).
