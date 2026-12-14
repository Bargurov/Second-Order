## Placebo and summaries

For each evaluated primary, deterministically select up to 50 evenly spaced
control anchors from the preceding calendar year, with endpoints before the
event anchor and an exclusion gap of at least h sessions. Dates are chosen by
calendar/history availability, never by favorable outcome. Each control refits
its own model, ending 10 observations before that control's own anchor, and uses
its own preceding 250-session reference.

Report selected/eligible/unavailable control counts and their measured rates.
20/60/20 is not an asserted market baseline or significance threshold.
Reference windows and control dates overlap; their count is not independent n.

Research summaries use primary legs and usage=research only. Keep evidence
classes separate. Show supported/contradicted/inconclusive rates with an explicit
eligible denominator, plus pending/excluded/unavailable coverage and story groups.
Every summary names exactly one rules configuration (64-character hash, echoed
with its version). Only evaluations under that configuration are considered,
including when picking each hypothesis's latest evaluation; an unknown hash gives
an empty summary. The stored configurations can be listed first; they are never
pooled. Repeated evaluations are not new hypotheses. Showcase cases and
superseded/post-outcome revisions cannot improve research scores, and a hypothesis with any
leg on a demonstration series never counts, whatever its recorded usage.
