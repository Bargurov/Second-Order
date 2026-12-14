## Related research (navigation to library content)

`second_order/related_research.py` (related-research-0.1, view related-research-view-0.1), served by
`related_api.py` (GET only). Navigation to existing cases, apart from Related Cases' matching; never a comparison of
mechanisms, a prediction or evidence. Inputs: the event's own stored title (or headline), feed excerpt (or supplied
source text), address and stated date; saved headline classifications are not used. Targets: the case library's cases
and the historical cases. Nothing is stored or fetched; selection runs on each read. A case library that is not
installed gives no library links and a note; an invalid one is refused.
- Event date: the calendar date its feed timestamp or operator-supplied time states, as written (no zone conversion);
  unreadable or absent gives none.
- Event-specific address: https, no fragment, credentials or port, host and path in EVENT_ADDRESSES (EIA
  todayinenergy/detail.php with exactly id=<digits>; Federal Reserve press-release pages and dated G.17/H.8 release
  folders; BLS archived release pages; BIS press releases; Treasury press releases; WTO news pages), query kept exactly;
  anything else (landing pages, BLS's current-release pages) is not event-specific.
- Rules, in order:
  ```
  same_event(e): a = address(e) is event-specific; exactly one target cites a; date(e) is stated;
      every held event (Inbox items and retained entries, verified captures) citing a states date(e); date(e) = the
      target's publication date.  If a is cited but any condition fails: no link, a note, and the citing targets are
      held back from the weaker relations.
  release_family(e): family_of(title(e), url(e)) = (f, d) (the title names d's pattern and the address is on f's host
      and path); date(e) is stated; candidate = the latest target with family f and date <= date(e) (ties by ID); the
      link states d against the target's document, the time between them and the target's reference period.
  topic(e) for each topic t: every term group of t is found in e's own text (whole words, case-insensitive); date(e) is
      stated; t's case has date <= date(e).  Each topic's case must state every group in its own title or summary, or the
      vocabulary is refused (500).
  A topic may carry a stated difference that each of its links includes (trade-environment-wto: the forums differ).
  links: same_event, then release_family, then topics; each target once (strongest kept); historical targets the
      event's stored, verified historical match lists as related are dropped; at most MAX_LINKS = 4.
  ```
  Later targets are counted and noted, never suggested. Each link carries the target's status (editorial: AI-assisted,
  not human-reviewed, not research evidence, source read online and not retained; historical: facts quoted from a
  retained page, source-check state) and its writing date, marked as after the event when it is.
- Route: GET /api/related-research/events/:kind/:id; 404 for an unknown kind or event. Verified with SYNTHETIC events;
  the real collection was read once in a private local acceptance run (not committed).
