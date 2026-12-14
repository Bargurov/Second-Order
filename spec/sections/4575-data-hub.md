## Data Hub

The four weekly distillate flows and two additional CBS price indices bring the catalog to 27 series
across five families. The weekly source record supplies the series labels and units. The stock record links
to the administrator's historical analogues page. The long-history command reads retained files separately.

Each CBS series page includes `next_release` from the Israel overview calendar. An absent, unreadable
or expired calendar yields null. The copyable commands target the selected series or all three indices.
The schedule supplies no publication timestamp or freshness deadline.

### Event cases (0.5.97)

The administrator opens `/events/event/<id>?case=1&version=N` from Events, a manual event
or a manual event citation in Data. The preceding version is compared by default. An optional
`from=M` chooses a strictly earlier version. The first version stands alone. Invalid addresses,
unavailable records or incompatible histories never fall back to another version. A failed baseline
does not suppress a valid selected record. The case reuses the existing validated manual-event and
personal follow-up reads, with no additional write route or external request.

Pair measurements by kind and series. A new observation, a same-day correction and a new
receipt of the same value are distinct. Compare exact decimal strings after removing insignificant
zeros. Preserve Fuels display precision. Duplicate keys, unavailable values, inconsistent units or
contradictory values from one file cannot establish a change. A Data link selects the cited EIA
series by `vintage=<sha256>&observed=YYYY-MM-DD`. Only the exact, verifiable stored file under
unchanged terms and one non-null observation at that date can satisfy that address. A manual event
citation may carry a numeric version. An unversioned citation cannot link to a case.

The evidence test filters only the pinned citations, using an inclusive local receipt in UTC at
microsecond resolution. A revised text uses that version's receipt. An unknown time cannot meet a cutoff.
A report omission removes all citations of that exact content digest. A file omission hides all
measurements from that snapshot in both columns. Neither is evidence of a real-world deletion.
Different digests do not establish independent origins. Partial or missing attributions never
support an explanation. Unattributed ideas stay hypotheses. A passage match establishes no causation.
The test hides the explanatory text and current follow-ups. It resets on changing event versions.

Only verified follow-ups matching the event, version and signature can supply a save time.
This is a reconstruction from retained evidence, not an immutable capture of the original screen.
Gaps and questions remain separate from measurements. A distillate link asks for the cited week in
the historical comparison. Missing history offers a separate explicit action to open available weeks.
Company context confers no attribution. Cases are excluded from research and have no computed crack.

The administrator's page of every figure the site holds, `/data` (overview) and `/data/series/<id>` (one series), in the top bar's Data section (admin and local-operator builds only; the Client build carries neither the page nor its code, and no route is readable under /api/user/). It answers, per series: where it came from, what this machine holds and since when, what is missing and why, how it was revised, and which pages and saved records use it. Reading a page never fetches, writes, refreshes or calls a model; the only requests are `GET /api/data` and `GET /api/data/series/<id>` (with the optional `vintage` and `against` choices).
- Read: `data-hub-view-0.1` over the catalog `data-hub-catalog-0.1` (`content/data-hub/catalog.json`, with `calendars.json`) in `second_order/data_hub_*.py`: `data_hub_catalog` (the catalog and its refusals), `data_hub_sources` (the folders: EIA prices and weekly snapshots, the H.15 market store, the research store, the CBS folder), `data_hub_series`, `data_hub_rates`, `data_hub_cbs`, `data_hub_rows`, `data_hub_view`, `data_hub_series_view`, `data_hub_uses` (which saved records cite a series) and `data_hub_api` (the two routes, registered by `create_app`).
- Five families: EIA prices, EIA weekly, H.15, FRED and CBS. FRED is coverage only: no value, chart or revision is shown, whatever the snapshot holds.
- States, from what is held: "Never requested" only when nothing at all is recorded. A series that no verified file holds but a refusal reads "Never stored" and names the newest refusal and its day, on the overview row and the series page; stored values whose newest request was refused or failed read `last_request_failed` ("the last request failed; values shown are from <day>", the Desk's rule and the Events home's words for CBS), and an older refusal is a timeline fact only. A reader that holds evidence but no usable vintage names its reason: an H.15 series what is retained or recorded (`no_evidence`, `request_recorded`, `package_unvalidated`, `package_refused`, `snapshot_without_package`, `package_does_not_verify`, `snapshot_does_not_verify`, `store_unreadable`); CBS whose every request failed `last_request_failed`, with the Desk's not-held sentence; CBS whose every month is stated under two bases `held_not_charted`; EIA prices holding only another provider's files `terms_changed`, with the Fuels page's sentence; a series holding stored files that cannot be verified (an unreadable committed record) `unverifiable`, with their values withheld; a series whose only files were refused keeps `never_stored`. A stored EIA file whose terms differ from today's committed record is flagged `terms_changed` and keeps its values as held; when the newest stored file is flagged the series reads `terms_changed`, with the Fuels pages' sentence.
- CBS: a month version is not a retrieval. The header counts CBS's requests (the view's attempts) and its month versions apart, the last request is the view's last success, the default comparison is the newest month with two versions, and a month stated under two bases reads unverifiable, never "not requested".
- Access: the routes have no entry in `auth.route_kind`, so as every /api route not listed public or user they are the administrator's: no session is 401, an ordinary client 403. No method but GET exists, and a read changes no file.
- Words: a time is shown under its own name (period, published, retrieved, first held, the server's Last-Modified, the package's prepared stamp); none is derived from another. The page shows one Copy button per series, which writes the refresh command to the clipboard; nothing runs it.
- Marks and reasons: a vintage held under an earlier source-terms record (its own `terms_changed`, looked up by vintage id) is marked wherever it is shown: the selected line, the chart caption's solid or dashed line, the observations summary, its timeline row, and the revisions, which name the older side, the newer side or both and say that a difference across such a pair may reflect the change of record and not a revision by the provider (the numbers are still compared as held); an unflagged vintage is never marked. A refused or unverifiable timeline row shows its own stored problem after its state ("Refused: <problem>"); a restricted (FRED) row never carries one. When a family's committed source record (`content/fuels/sources.json` or `content/fuels/weekly-sources.json`) cannot be read, every stored vintage of that family is withheld: state `unverifiable`, no value anywhere in the reply, its problem naming the record file and quoting the loader's sentence; a series holding such affected (stored) files reads `unverifiable`, never an ordinary freshness state, with its values withheld; a series whose only files were refused keeps `never_stored` or `last_request_failed`, with its reason (a refused retrieval); a readable record that differs is a permitted historical terms change: `terms_changed`, flagged, values shown.
- Check: `python -m unittest tests.test_data_hub_access tests.test_data_hub_api tests.test_data_hub_catalog tests.test_data_hub_cbs tests.test_data_hub_rates tests.test_data_hub_series tests.test_data_hub_sources tests.test_data_hub_uses tests.test_data_hub_view tests.test_spec_files tests.test_export_mentions_private`; `cd frontend; npm run build; npm run test:browser:data-hub` (SYNTHETIC world through `tests/review_browser_server.py --data-hub`, at 375, 390 and 1280 px; it counts the top bar's sections it finds). Design: `docs/superpowers/specs/2026-12-13-economic-data-hub-design.md` (private; not in the public repository).
- Data Hub checks missing, stale and revised series automatically when the overview opens.
  Select a count to narrow the list. Open a series for its retained versions and refresh options.
- The page requests `GET /api/data?quality=1`. The original overview reply stays available without
  the query. The checks read only retained evidence and never request, refresh or write data.
  Current terms, exact decimals and verified stored versions govern comparisons. A filled null
  alone is no revision. Missing periods are gaps in the latest covering record between listed
  endpoints, excluding named closures. The age limit applies to the last usable observation
  (month end for monthly series), even after a failed request. Unavailable checks stay unknown.
  No check establishes a publication time or a publisher's latest value.
