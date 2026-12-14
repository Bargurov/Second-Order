## Research readiness (Hypotheses, read-only)

`second_order/research_readiness.py` (research-readiness-0.2), served as GET `/api/lifecycle/readiness?published=`
for the server's one store and printed by `research-readiness [--db] [--published] [--packages-dir]`. For one
publication date (default: today in New York) it reports every registry entry and keeps three questions apart:
- Freeze readiness: a source-bound entry is ready when a snapshot of its provider verifies (verify_snapshot), was
  received before now, classifies the last expected session before the publication date (Snapshot.coverage, freshness
  policy B's own test) and gives at least one horizon the scorer's reference windows under the active rules
  (snapshot_readiness, as check_history uses it). No other threshold is applied. A provider is ready only when one
  snapshot serves all of its observables, because a hypothesis binds one provider and one baseline. Otherwise the
  entry is waiting (that session has not ended) or needs a baseline, with each blocker named, and the next explicit
  action: import a kept package that reaches the session, validate a kept package, approve one H.15 download, run a
  FRED import (network, key), or import again with an earlier start. An H.15 download is proposed only from 4:15
  p.m. New York time on the weekday after that session (h15_release, the rule the outcome plans share: the Board
  posts the release on business days at 4:15 p.m. with the previous business day's values, and a holiday or a
  closed Board only delays it); before then the action says to wait for that release, and a waiting H.15 entry names
  it.
- Outcome data: the expected scoring window on the SIFMA calendar for a freeze on the New York freeze date (the
  lifecycle's rule). Outcome data cannot exist before a target date ends, so their absence never blocks a freeze.
- Research use: not possible while INCLUSION.md's status (quoted from its Status line) is unchanged, the freeze-draft
  command and the interface freeze showcase drafts only, and every connected observable is dated, not timed (the
  research timestamp gate records such a research leg as unavailable, except a prospective research hypothesis on the
  Board's two H.15 yields alone, which rule daily-h15-research-0.1 measures; that rule does not open intake).
- Registry concepts without a source (yield:us2y, yield:us10y, index:dxy, fx:usdils, the futures, us_equity and
  us_etf) are reported as concepts with no provider and no held data, never as operational: a freeze on them could be
  stored by the general freeze command, but every leg would be unavailable. The demo fixture is reported apart
  (`demonstration`, and provenance.fixture = demo-market.json): FICTIONAL demonstration series that cover no registry
  concept.
- Reads only: nothing is imported, validated, migrated, frozen, evaluated or fetched, and no key is read from the
  environment. Plain-language answers come first; the snapshots, packages, rules hash, calendar identity and policy are
  returned as technical provenance. The page refuses a reply whose parts disagree (a ready provider without a shared
  baseline, a registry concept with a provider, an entry that is not ready without a reason).
- Verified with temporary stores and SYNTHETIC packages, including a SYNTHETIC dry run from readiness through freeze
  to outcome readiness and a SYNTHETIC rehearsal of one pilot night through the assessment
  (tests/test_pilot_rehearsal.py); on the real store it was run read-only, with every file's hash, size and time
  unchanged.
