## Prepared Dossier views

`prepare` is the explicit step that writes Dossier views; GET routes only read the
prepared files. Fixture showcases, two fictional events, are evaluated offline from the
committed FICTIONAL demonstration series: fixtures/demo-market.json (demo-market-0.1), whose
every number second_order/demo_market.py invents (a test checks that the committed file equals
its output byte for byte; its timestamp basis is fictional_daily, never observed). Their views
carry the limitation "Fictional demonstration data", and each series caption names the
provider fictional-demo and the generator version.
`prepare --db` also reads the frozen, baseline-bound store cases through a
read-only connection, so the store is never written or migrated:
- A case with no stored evaluation is shown as "Not yet evaluated", with no
  evaluation, chart or reference distribution.
- A stored evaluation is authoritative: it is never rescored under the current
  rules and never re-pointed at a newer snapshot. If a case has several stored
  evaluations, one must be chosen (`--evaluation HYPOTHESIS=EVALUATION`) or
  preparation fails.
- The chart and reference distribution are rebuilt only from the pinned baseline
  and outcome snapshots, the recorded rules and the recorded evaluation clock. The
  rebuilt evaluation must equal the stored one exactly, or preparation fails and
  writes nothing.
- Views show baseline and outcome snapshot IDs, vintage dates and retrieval times,
  the recorded rules, the daily measurement convention, FRED observations as New
  York dates, and FRED's attribution.
Manual prospective cases are labelled as such, and the retrospective and fixture
caveats do not apply to them. View version: dossier-view-0.3 (0.3 changed only the fixture
showcases' series provenance, limitation and captions; a store case's view is as in 0.2).
A prepared folder written at 0.2 is refused by the client ("This client reads
dossier-view-0.3; …") until `prepare` rewrites it.

Per-assessment preparation (assessment_records.prepare_dossier, lifecycle-dossier-0.1)
builds the same store view for exactly one hypothesis and one of its stored evaluations,
with the same exact-reproduction check, and writes it once to
`<store stem>-dossiers/<hypothesis id>/<evaluation id>.json` beside the store (with the
view's SHA-256, the preparation time and its assessment action, if any); it never
rewrites that file, `data/prepared` or any other view, and records nothing in the store.
Reading it (GET) checks the file's fingerprint and identities and that its evaluation
equals the stored one (a file prepared at dossier-view-0.2 is still read, since the store
view is unchanged in 0.3; any other view version is a problem and is not shown), and
reports, separately, whether each pinned snapshot still verifies in the store
(snapshots.verify_snapshot) and whether its raw source file is held here; a snapshot's
observations are copied in the store, so it does not need the package folder. Reads never
evaluate, import, prepare or fetch.

The client refuses an internally inconsistent view rather than repairing it: a drawn
series or ranking before evaluation, a missing leg result, or a daily-date series
without its recorded New York anchor dates. Its tests read store-backed views
captured from the real preparation (`frontend/tests/fixtures/`); a backend test
fails when those captures drift from what `prepare` produces.
