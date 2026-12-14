## Israel inflation analogues

The administrator screen at `/israel/analogues` reads `GET /api/israel/analogues`. An optional
`month=YYYY-MM` selects an earlier index month. The default is the latest month in the verified local
long history for CBS general CPI 120010. The monitor's short series supplies no observations.
The read writes nothing and makes no provider requests.

This is an exploratory reconstruction from current archive versions. It creates no frozen method,
research score, prospective observation or formal analogue report. The strict frozen-report gate remains
in force. The draft in `content/israel-analogues/` declares the state and method. The screen identifies the
method and inputs by digest, shows the retrieval date and identifies any disagreement with retained
printings through the target. A verified release supplies its own time. Otherwise availability has precision
of the following calendar month. There is no as-of-day or original-vintage claim.

- Require continuous data from January 1999, when the housing measure changed, through the selected month.
  Reject a base conflict, unlinked level, failed reproduction, missing annual change needed by a state or
  release outside the regular publication month. Compute changes from exact linked levels across rebases.
- Match the printed 12-month inflation rate and its change over three months in percentage points.
  The earliest full state is April 2000. May 2000 supplies the second state needed for the band calculation.
  Explain the rate shift by the quarter entering, the quarter leaving and the rounding residual.
- Set each exploratory band from half the population standard deviation of that feature over complete
  primary states through the selected month, rounded half-even to 0.1 pp with a minimum of one step.
  The same bands apply to a second comparison starting in January 2003. Replaying an earlier month
  discards later observations before calibration and matching.
- The monthly matching core requires a full year of follow-up through the target. No seasonal filter
  applies. In a run of qualifying months at most two months apart, keep the smallest maximum ratio of
  feature distance to band, breaking ties toward the earlier month. Retain representatives at least
  twelve months apart, closest first. Show exclusions, complete blocks, maximum separate starts and
  checks with narrower and wider bands, standardised distance and a 12-month path of annual rates.
  The path cap is one annual-rate band. A path ends at its era boundary.
- A pool below ten separate starts withholds episodes. One to four episodes are isolated parallels.
  Five or more allow a median and range at +12 months only, alongside references for all eligible months
  and headline-only matches. The latter need the same minimum. No shared-outcome independence is
  assumed for the overlapping all-month reference.
- Each episode shows cumulative forward price changes over the following 3, 6 and 12 months.
  The first two use the linked index and show all other years with the same starting calendar month
  and a complete horizon in the era through the target. The last uses the printed annual change.
  The annual rate carried into each horizon, new component and rounding are context only.
  The chart aligns each episode with the selected month, whose line always stops at month zero.
