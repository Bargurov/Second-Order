## U.S. distillate physical balance

The administrator page at `/fuels/balance` reads `GET /api/fuels/balance`. Both accept a `week` query
in YYYY-MM-DD form, ending Friday. By default the page uses the newest week for which one verified
retrieval holds all five series and the previous stock level. If no retrieval qualifies, it reports
the missing week or inputs. A later single-series file cannot advance the balance. The page URL accepts
`vintage=first_held` or `vintage=later` (default). The reply includes both selections, any revisions,
retained source identifiers, unverified series states and the synthetic marker.

All arithmetic and check decisions use the existing exact engines. JSON numbers are for display. A
weekly rate in thousand barrels per day (kb/d) is multiplied by seven and the sign in the definition.
Reported stock change less that signed sum is the reconciliation gap. The page shows a failure outside
the rounding bound without adjusting any observation. Product supplied is EIA's residual. It cannot
distinguish consumption from changes in downstream inventories. Neither the identity nor any share
establishes causality.

The weekly comparison uses one set of four or five eligible years for every term. Each year omitted
is named with a reason, including the export undercount window from 29 October 2021 through 4 March
2022. The trailing four weeks and the follow-up window each carry their own common set and flag
repeated or skipped matches with the date, preserving the original weights. The independent stock-level
range still requires all five years.

The page uses the unreviewed interpretations in version 0001. A change above the seasonal average
only receives the two interpretations that apply in either direction. The private build
draft stays outside the reader. Each check reports its own state. A failed reconciliation withholds
the affected interpretation or check. Scheduled times come from the approved trial and standing
schedule within their coverage. Retrieval times remain distinct from the publisher's release date,
which is available only for the newest week in a history file. The page reads local files, contacts
no provider, writes no report and adds no research score.
