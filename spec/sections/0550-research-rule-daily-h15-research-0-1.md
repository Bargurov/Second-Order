## Research rule daily-h15-research-0.1

The owner chose this narrow rule (option B) on 2026-12-12. It lifts the research timestamp gate for one class of legs
only. The decision memo is docs/reviews/2026-12-12-h15-research-rule.he.md (private; not in the public repository).
The rejection checks are docs/superpowers/specs/2026-12-12-daily-h15-rejection-checks.md (private; not in the public
repository); their evidence is in research/daily-h15/.

- Scope: a prospective research hypothesis whose every leg is `yield:ust2y_cmt_h15` or `yield:ust10y_cmt_h15`. Each
  leg is measured on the Board's own series (registry source `board-h15`) under the daily date convention. These keep
  the gate, and their legs are recorded unavailable:
  - FRED and EIA series;
  - replay;
  - a hypothesis mixing these legs with any other;
  - an H.15 ID measured on another source;
  - every other date-only series.
- Measurement is unchanged: `daily_ny_date` anchors, rules 0.5.0, freshness policy B, and history only from the baseline
  received before the freeze. A leg under the rule records `research_rule: daily-h15-research-0.1`. Every other leg's
  payload is unchanged.
- Pending comes before unavailable. With the gate lifted, a leg whose scoring or target observation is not yet in a
  received package is pending. Unavailable stays final: a missing session in [S, T], fewer than 120 reference windows,
  or no observation before the publication date.
- The headline label comes from the first package that covers the target: the earliest-received usable outcome
  snapshot whose dates reach the primary leg's target, or that already decides it as unavailable. It is found in the
  inventory, never among the evaluations an operator chose to record. Which evaluations were made, and in which order,
  never chooses it. Each frozen hypothesis under the rule is in one state:
  - labelled: the primary verdict of a recorded evaluation on that first snapshot. An unavailable verdict there is the
    label too.
  - evaluation required: that first snapshot has no recorded evaluation deciding the primary leg under the selected
    rules and under this rule. A result on a later package is never shown as the headline.
  - package unresolved: a package received no later than that first snapshot may hold the target, and either it is not
    in the store as a usable snapshot (not imported, imported from after the publication date, not validated) or the
    kept package itself does not verify. Each such package is listed with what it needs.
  - pending: nothing in the inventory covers the target yet.
- A later package that changes the primary result is listed beside the label as a revision and never relabels.
- Records made before the rule. The rule left the rules unchanged, so a record made by an earlier build, under the
  timestamp gate, has the same rules hash as one made under the rule. The rule's summary therefore reads only an
  evaluation whose every leg carries `research_rule: daily-h15-research-0.1`, for its labels, revisions, counts and
  rates alike. An evaluation under the rule on a usable snapshot marks every leg, because a usable snapshot holds every
  leg's Board series; so an unavailable verdict under the rule, such as a session the Board states as ND, stays the
  label. Stored evaluations are never changed or removed: evaluating again under the rule adds a record beside the old
  one. A record with no marker, another rule's marker, or the marker on some legs only is never read there:
  - on the first covering snapshot it leaves the state at evaluation required;
  - on a later snapshot it is never a revision.
- The inventory and its boundary:
  - The inventory is the store's Board snapshots, each verified, and the packages kept under the market-context folder
    the summary is given (`--packages-dir`, default data/market-context).
  - A package kept anywhere else is outside the inventory and cannot hold a label back, for example in a backup, an old
    worktree or another clone.
  - A kept package that is not in the store as a usable snapshot is judged by its acquisition and validation records
    only. If it may state a date after the freeze date, it holds the label back until it is imported, even when it
    would end before the target.
  - Missing evidence is not corrupted evidence. A verified snapshot whose package is outside the inventory is used:
    its copy carries its own SHA-256. Its result says `package_status: outside_inventory`.
  - A kept package that does not verify holds the label back whenever it could decide the first result. That is, it
    was received no later than the first package that covers the target and may state a date after the freeze date.
    This holds even when the snapshot imported from it still verifies. Restoring its original bytes lifts the block.
    A corrupted package received later does not block, and a revision from it says
    `package_status: does_not_verify`.
  - Receipt times are those recorded at acquisition. A package whose records do not verify is placed by the request
    time in its ID, which is no later than its receipt.
- Summaries: `scoreboard --rules-hash` reports the rule's own summary under the key `daily-h15-research-0.1`, for one
  rules configuration, never pooled. It contains every frozen hypothesis under the rule with its state, label and
  revisions; counts by label and by waiting state; rates; and the inventory it read. It reads the store and the package
  folder only. It never imports, evaluates or fetches.
- One hypothesis, one summary. The rule's summary is read first, and the hypotheses it holds are its membership,
  waiting states included (evaluation required, package unresolved, pending). In the same report, every record of
  those hypotheses is left out of the ordinary research summaries (prospective and replay), whatever marker it carries
  or lacks. So a hypothesis under the rule whose records were all made before the rule is never counted there, and the
  two summaries never share a hypothesis, a story group or a count. No marker is read for this, so a foreign or
  malformed marker on unrelated research never hides it. Each ordinary summary says how many hypotheses were
  summarised apart (`summarised_apart`).
- Without the package inventory (the scoreboard function alone, as in the demo), the ordinary summary cannot know the
  rule's membership. It then leaves out a record carrying a rule marker on any leg, as before. Two limits follow: a
  hypothesis under the rule whose records were all made before the rule is counted there, and unrelated research
  whose record carries any marker is left out. The `scoreboard --rules-hash` report never has these limits.
- Research intake is unchanged: INCLUSION.md, the pilot and its documents are untouched, and a showcase case never
  becomes research.
- The checks of 2026-12-12:
  - the H.15 date is Treasury's quote day: 213 of 213 sessions match (passed);
  - ND on sessions: 0 of 462 (passed);
  - placebo near 20/60/20 (passed, the 2-year at the 10-point edge with p = 0.21);
  - revisions: insufficient evidence, with 9 comparable dates of the 60 required;
  - pilot nights: insufficient evidence, 1 of 3.
  The owner ruled that the rule may be built with that evidence. Both thin checks must pass before any decision to open
  research intake under it.
- With about eight statements a year, results under the rule are descriptive. Two maturities of one curve are not
  independent evidence.
