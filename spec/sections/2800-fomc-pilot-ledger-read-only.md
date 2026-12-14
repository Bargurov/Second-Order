## FOMC pilot ledger (read-only)

`second_order/pilot_ledger.py` (fomc-pilot-ledger-0.3), printed by `pilot-ledger [--db] [--definition] [--table]`.
It reads content/pilot/fomc-pilot.json (fomc-pilot-0.1: the scheduled statement dates, each with story ID
fomc-<date>; the start timestamp, null while the status is proposed and required once approved; the fixed legs; and
the owner's not-held, missed and note fields) and the research store, opened read-only.
- One case per statement: the story group's first freeze, ordered by freeze time and then hypothesis ID. Later
  versions (another direction, horizon or text) are listed as extra freezes, never counted, never a replacement;
  their assessments are listed, not counted. A first freeze outside the rules (another publication date, frozen
  after New York midnight, not a prospective showcase) makes the statement missed. A first freeze whose legs differ
  from the definition (identified by observable ID: a swapped primary, a missing or extra leg, another horizon) is
  nonconforming: frozen and shown with its reasons, never in the summary, never replaced. A hypothesis on a
  statement date under another story ID is listed as unmatched.
- The start: start_utc is a UTC instant before the first statement's expected publication (2:00 p.m. New York
  time). A case whose stated publication time is earlier, compared as instants, is before_start and never
  included; with no case, the expected publication is compared.
- States: not_started (no start timestamp), before_start, scheduled, open, pending, assessed (by the case's first
  evaluation), nonconforming, missed (the owner's reason or "no freeze recorded inside the window") and
  not_held. Counts reconcile: scheduled = not held + not started + before start + upcoming + included; included =
  frozen + missed; frozen = pending + assessed + nonconforming; extra freezes are listed apart. The summary
  (primary and secondary labels, eligible, and "k of E eligible primary legs had observations consistent with the
  frozen hypothesis") is built from the assessed, conforming cases only; labels are read by observable ID.
- Each statement's freeze window: from the Board's release of the session before it (h15_release) to New York
  midnight, in New York time and converted per date to Israel time.
- Reads only: nothing is written, frozen, assessed or fetched. Verified with SYNTHETIC hypotheses frozen through
  the app's routes and SYNTHETIC records in temporary stores (tests/test_pilot_ledger.py): later versions leave the
  count unchanged; a first freeze with horizon 1, a swapped primary, or a missing or extra leg stays out of the
  summary; publication before and after the start on the same day, in different offsets.
- Practice (0.5.47): tests/pilot_drill.py runs one SYNTHETIC case by hand, with the Hebrew steps in
  docs/pilot/fomc-pilot-drill.he.md: draft, preview, freeze, outcome download and import, assessment, and the journal.
  It is test infrastructure in a practice folder outside every checkout (default: second-order-pilot-drill in the
  system's temporary folder): its own store, one kept and validated SYNTHETIC H.15 package (through 2026-12-08,
  requested at 4:30 p.m. New York on 2026-12-09), the committed showcase Dossiers and a byte copy of
  content/pilot/fomc-pilot.json, which is only read. Its server answers on 127.0.0.1:8765 (port 8000 is refused) on a
  simulated clock (integration_controls.Clock; the computer's clock is neither used nor changed) that starts at 4:35
  p.m. New York on 2026-12-09 and moves by `clock night|outcome-early|outcome`; its outcome download goes to an
  in-process fake of the Board's server that answers only with the sessions posted by the simulated time (4:15 p.m.
  New York, the next weekday), and the Event Inbox's feeds refuse every request. `ledger` reads the drill's store and
  copy at the simulated time. tests/test_pilot_drill.py drives the whole case through the app's routes (every
  database it opens is in the practice folder, no socket is opened), and `npm run test:browser:pilot-drill` walks it
  in the pages at 1280 and 375 px, every step fitting a phone's width.
