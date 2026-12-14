## Deterministic measurement

Equities and ETFs: adjusted prices and aligned SPY; estimate alpha/beta over
250 daily returns, ending 10 observations before event_anchor, whatever the
freeze time. If that pre-event history is unavailable the leg is unavailable;
later history is never substituted. Measure CAR from score_anchor: the sum of
daily asset returns minus alpha minus beta times SPY's daily return. The record
keeps the fitted window's first and last price timestamps, return count, alpha
and beta. This is relative-market evidence; it can differ from the asset's
absolute direction.

Other registry entries: percentage price/FX/index return or yield change in bp.
Futures require identified same-contract windows; unknown rolls are unavailable.
Crack spreads as research observables, their USD/barrel units and verified roll handling
wait for milestone 2. The fuels page's computed reference crack (Fuels page, below) is not an observable.

Multiply event and reference changes by the expected direction.
Use the preceding 250-session reference grid, ending at the pre-publication
event_anchor, so the event's initial reaction never becomes ordinary history.
Each reference window has the same horizon and transform. As a second guard, a
model fit must also end at or before the last observation available at effective freeze.
percentile_rank = (count(x < move) + 0.5 * count(x == move)) / n.
At least 120 usable comparison windows are required; this is availability only.

- supported: signed_move > 0 and percentile_rank >= 0.80.
- contradicted: signed_move < 0 and percentile_rank <= 0.20.
- inconclusive: otherwise.
- unavailable: insufficient/missing/unverified data, timestamps, model or calendar.
- pending: the scheduled horizon has not elapsed at the evaluation clock.
- excluded: the headline reports this measured move and the scoring and event anchors coincide.

The dossier follows its primary leg; supported plus a contradicted secondary is
mixed. Supported plus missing/pending/excluded secondary evidence is incomplete.
Other horizons may be shown descriptively later; they never change the scored label.
