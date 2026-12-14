## Anchors and clocks

event_anchor is the last supplied observation before publication.
Replay uses an explicit simulated freeze at publication and scores from event_anchor.
It remains subject to model-memory and data-vintage limitations.

Prospective equities/ETFs use regular-session measurement on the supplied calendar.
A freeze outside a regular session scores from the last regular-session close
strictly before the freeze. A freeze during a session, including at its close,
scores from the first regular-session close after the freeze. Every regular
session visible before the freeze therefore stays unscored. This is close-to-close
regular-session measurement: extended-hours trading before the freeze may already
have reacted. A missing observation at the anchoring close makes the leg unavailable.
Futures and all other instruments keep the conservative policy: the first
observation strictly after freeze. The event_anchor-to-score_anchor interval is
shown as unscored.

Daily date convention (anchor policy daily_ny_date, the source-bound yields):
Treasury documents quotes "at or near 3:30 PM" but no bound, so no intraday time is
claimed or used. Only America/New_York calendar dates are compared. event_anchor is
the last observation dated before the publication date, so the publication date
never enters reference history. A prospective leg scores from the first
observation dated strictly after the freeze date; a replay scores from
event_anchor. Records label this as a daily measurement convention, not a
verified timestamp; the research gate still requires observed timestamps, so
these legs cannot enter research summaries, except under rule daily-h15-research-0.1
(section "Research rule daily-h15-research-0.1"). A snapshot that does not yet contain
the scoring or horizon observation leaves the leg pending, not unavailable.

Calendar cross-check: SIFMA's recommended US bond-market schedule (via
pandas_market_calendars, version recorded) documents expected gaps; it is not
Treasury's observation or publication calendar. At import every provider date is
classified. Explained gaps leave the grid: a missing value on a SIFMA holiday, or
a case covered by a versioned exception citing issuer documentation
(market_calendar exceptions file). Everything else stays in the grid, and an
unexplained missing value, an absent session or a value on a SIFMA holiday
without such an exception is kept as missing. Horizons are never compressed.

Use supplied, verified session/settlement calendars. Do not invent business days,
ignore holidays or compress horizons around missing values. Observation timestamps
and source availability are distinct metadata that the live adapter must verify.
