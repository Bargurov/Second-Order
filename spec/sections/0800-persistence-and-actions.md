## Persistence and actions

SQLite append-only hypotheses and evaluation rows. Changes create versions.
Store schema 2 adds append-only market snapshot and freeze-binding tables; schema 3 adds
the append-only freeze_actions table (action_id = the approved preview's SHA-256,
hypothesis_id unique, recorded_at, payload: the approval's binding, effective content
SHA-256, freshness and readiness reports and scoring window); schema 4 adds the append-only
assessment_actions table (action_id = the approved assessment preview's SHA-256,
hypothesis_id, evaluation_id unique, recorded_at, payload: the approval's binding and
approval), written in its evaluation's transaction (store.record_assessment). A new store
is created at schema 4. Write commands accept schema 2, 3 or 4; an interface freeze needs
schema 3 or 4 and an interface assessment schema 4. A store is upgraded only by the
explicit `store migrate` command (or the interface's explicit upgrade action): one
transaction that adds tables (schema 1 gains those of schemas 2 to 4, schema 2 gains
freeze_actions and assessment_actions, schema 3 gains assessment_actions) and proves every
existing row unchanged; store_meta keeps its earlier rows and gains the migration's own.
Read commands accept schemas 1 to 4 read-only and never migrate. Foreign databases are
refused by every path.
Hash the event date with input/engine provenance. Evaluation records include rule
configuration/hash, data hash, anchors, reference endpoint and the evaluation clock.
GET/read paths never fetch providers. Model calls are explicit billed actions;
the Tracker's paid path shows the cost decision before submitting a call.
Every HTTP route, static client files included, rejects a foreign, missing or malformed
Host before reading records. Plain reads need no Origin or action header; explicit
writes retain their additional same-origin JSON checks.
