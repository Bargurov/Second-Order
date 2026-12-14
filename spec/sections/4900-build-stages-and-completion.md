## Build stages and completion

Stage 1: strict schema, registry, anchors, scoring/OLS/placebos, append-only core,
offline CLI, behavioral tests and two showcase illustrations (now fictional events on fictional demonstration
series).
Stage 2: dedicated price adapter/calendars, Claude structured-output adapter,
FastAPI read/action separation and three React routes. Stage 2 also resolves:
- Scoreboard selector (resolved in 0.4): research summaries select exactly one
  rules configuration by hash; a read-only reader lists the stored configurations.
- Late-freeze estimation (resolved in rules 0.4.0): the equity model is fitted
  before event_anchor, so a late freeze cannot include the event reaction.
Then record a truly prospective hypothesis and observe its scored windows.
The prospective run demonstrates lifecycle operation, not model performance. Freezing,
outcome acquisition, evaluation, Dossier preparation and the lifecycle journal are
available through the interface (Hypotheses), verified with synthetic data and fake
transports; a real prospective trial through it is a later, separately approved step.

MVP completion requires the three real routes, strict live model output, fixtures
that run on a clean clone, full-suite CI and a prospective lifecycle demonstration.
A screenshot goes into README when the Dossier exists.

Outside MVP: scheduler, automated ingestion/clustering, engine promotion,
LLM explanations of failures, crack-spread flagship and v1 overlays/apps. The one
exception the operator started is the manually refreshed Event inbox (above): explicit,
five fixed feeds, no automation. Its headline triage suggests possible same-event groups
within one explicitly approved selection; it is not automated clustering. Market context for
selected events (above) requests market data only on an explicit approval, from one fixed
source, and never scores, freezes or attributes anything. The event overview (above) only reads and joins records
through explicit links; it is not clustering. The Treasury findings pilot (above) runs
only on an explicit local check of already retained evidence and acquires nothing; so do
the industry findings (above), on G.17 pages retained by approved acquisitions, and the
electricity findings (above), on EIA Table 7.6 files retained by approved acquisitions;
and the cross-source comparisons (above), on both of those retained sources.
The fuels page (above) is a reference page: its spot prices are refreshed only by the explicit `fuels refresh` command, its
crack is computed and labelled so, and nothing on it enters research scores.
Review scope at roughly 800 lines per source file or 10K core lines.
