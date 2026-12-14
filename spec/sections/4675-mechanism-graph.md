## Mechanism graph

The Economic Mechanism Graph draws how a report's possible effects connect, from committed research objects only. A
projection says which field of which pinned source becomes which node, line, observation, gap or reference; code reads
every word, evidence state, direction and figure scope from that field, and nothing in a projection can raise a state
or add a claim. A path is never evidence: every line stands on its own source, and the view holds no path state, path
score or chain. Stage 1, described here, is the offline model with one projection (UNCTAD's Hormuz report): it has no
route, no page and no API, reads committed files only, never fetches and never calls a model. Its content and the
tests that read it are private: the public export leaves them out (the export protection, below).

- **Formats.** `mechanism-entities-0.1`: the registry, `content/mechanism-graph/entities.json` (private; not in the
  public repository), one entity per thing a graph can draw (id, type, name, scope, geography, words, optional kicker,
  sectors, `not_merged` and `measure`). One (type, name, scope, geography) is one identity, and two entities never
  share a word. `mechanism-projection-0.1`: `content/mechanism-graph/<anchor>/v<n>.json` (private), listed in that
  folder's private `index.json` (`mechanism-projection-index-0.1`: version, file, the SHA-256 of the file's canonical JSON,
  `published_on`). A published version never changes; a projection key the code does not read is refused, so a new
  field arrives only with code. `mechanism-graph-view-0.1` (a private format): the view of one anchor
  (`second_order/mechanism_view.py`), with nodes, lines, references, strands (each card's claim and falsifier),
  `not_connected`, the evidence sources with what each is cited for, and `notices`. A referenced fuels transmission
  channel is drawn as an object with its `lag`, `lag_sourced` and `lag_text` ("Lag (not sourced): ..." when the file
  says the lag is not sourced). Hormuz v1 draws 22 lines (5 supported, 14 hypothesis, 2 missing, 1 anchor) and 21
  nodes; `published_on` is null.
- **Read rules** (`second_order/mechanism_rules.py`, link cards only). A path step is supported when every evidence id
  resolves to a passage or figure with a locator, and missing otherwise (its gap says whether the card cites no
  evidence or cites evidence not located at a place in its source). Conditional reasoning and flips are
  hypotheses. An exposure is a hypothesis unless it is `affected` on located evidence; its evidence shows as
  background. An open question is missing, a `transmission_refs` item a reference, the index's report title the
  anchor. A figure read alone is an observation: supported, or computed when this project computed it from located
  reported inputs, else missing. The fuels transmission file's review text is read from its live review state.
- **Direction binding** (`second_order/mechanism_bindings.py`). Each line declares `bind`. An end is bound by the
  object's structure (an exposure names its party; the anchor's report title names the node drawn under it) or by
  quotes: `from`, `rel` and `to` must be in the field, in one clause, in the order a fixed lexicon of nine relation
  phrases (or an If or When condition, split at its comma) gives. The field is cut into segments at the start and the
  closing comma of every If or When condition (opening the field, after any quotes or brackets, or after ", so ",
  "; ", ". " or ", ") and at every clause break: a relation and its quoted ends lie in one segment, a line a condition
  directs quotes its start in the condition and its end in that condition's own consequence, and quotes that bind in
  two segments or two conditions are refused as ambiguous. A sentence end behind closing quotes, "?" or "!" is a clause
  break, and "when" opens a condition only at the field start or after a sentence end, "; " or ", so ". A relation
  fails closed: every if, when or unless word and its next comma cut it, and a relation in a condition with no comma
  of its own is refused. A condition's end is refused when any if, when or unless word lies between the condition's
  comma and it (except one directly after ", for example " or ", for instance ") or when it sits inside a condition
  nested in its consequence; a comma between two digits ("1,000") never closes a condition or cuts a relation. A
  quote names the entity whose word overlapping
  it is the longest of every current registry entity's, drawn or not, and it must be the bound node's, uniquely. A
  `from` quoted alone binds only inside an If or When condition. A negator within three words before the bound predicate
  refuses the line. Levels: `source` (both ends bound), `partial` (the assistant placed the start; never on a supported
  line) and `assistant` (`{"none": why}`, both ends still quoted; never on a supported line or where the structure fixes
  the direction). An unknown phrase is refused, never guessed. When the structure binds an end too, the binding's
  `how` gives the structure's reason first. Hormuz v1 binds 18 lines `source` and 4 `partial`.
- **Scope binding.** Every figure a line or observation cites is listed in its `figures`, as the node it describes or
  null, and no other key is allowed. The figure's whole (a share's denominator, else its label and scope), its place
  and its period must fit that node's `measure`. On a supported line the figure describes one of the line's ends. An
  observation reads a step or a figure; its figures describe its node or nothing drawn, at least one describes its
  node, and a figure read alone describes its node. An observation with no figure of its node must name the node in
  its own text, by the same longest-word rule. Each cited figure carries `of`, the node it describes. So the global
  one-third share cannot describe the Persian Gulf region's 2024 flow, which reaches the strait only as the card's
  open question.
- **What a projection cannot do.** An edge never sets `state`, `evidence`, `direction`, `conditions`, `review`,
  `text`, `level` or `structure`. A line reads a path step, conditional reasoning, an exposure, a flip, an open
  question or the anchor, never a figure or a reference. A label is words of the line's own field; `also_reads` adds
  conditional reasoning only. Each entity node finds one of its words in the text it is drawn from, and one entity is
  one node. A gap reads a field its source records as missing, from a source its node's lines or observations (or its
  line) read, and its text names that node (or one end of the line); code gives its kind (stage 1: `missing`), and a
  projection cannot set one. A reference starts at a node or line whose own lines or observations read the reference's
  source, reads a pointer and ends at the object it names (stage 1 draws one fuels transmission channel as an object,
  read from its pinned item). The anchor is `/anchor` of a link-card index, the index the view's one anchor line reads,
  and the projection's title is words of the report's title (the kicker stays free). A projection is AI-drawn: its
  review is `{"state": "not_reviewed"}` and `prepared_by` is "Claude (AI-prepared)", and nothing else is accepted.
- **Strands.** A line's strand is the strand of its own source (the anchor line and other sources that are not cards
  have none). Each link card a line or observation reads has exactly one strand, which shows the card's own claim and
  falsifier, and a card nothing reads has none; a strand's label is words of its card's title. A node's strand is the
  strand of every line (the anchor line aside) and observation touching it; a node touched by two strands, or by none,
  has no strand.
- **Staleness and pins.** Each source is pinned by the SHA-256 of its canonical JSON, and its kind fixes where it is
  read from. A link-card index is `content/link-cards/<its anchor's id>/index.json`; a link card names that index
  (`index`, a link-card index listed before it) and is read from the file the index lists for its id, version and
  SHA-256; the fuels transmission file is `content/fuels/transmission.json`; a general chain is
  `content/chains/<id>/v<n>.json` and a copper chain `content/theses/copper/event-chains/<id>/v<n>.json` (no read rule
  yet, so pinning one draws nothing). Any other kind is refused ("kind X is not known in this version"). Only a chain
  names `index_path`, and it must be the `index.json` beside the file it pins; a version and `published_on` come only
  from that index (chains) or the card's report index (cards), never from a projection. Every path is repo-relative
  POSIX (no `..`, `.` or empty segment, no absolute part, backslash or drive). A link card and its index are pinned
  whole, and their route is derived (`/link-cards/<anchor id>`): a different declared route is refused. Every field of
  a source is shape-checked, so malformed data is a named refusal. `content/fuels/transmission.json` is pinned per item
  (`/items/4`), so its live review fields stale nothing, and a read outside a pinned item is refused. A projection
  also pins every registry entity present when it is prepared, drawn or not; the registry grows only by appending, so
  an unpinned entity that comes before a pinned one is refused. A changed source, or a pinned entity removed or
  changed, refuses the view and names it ("the projection is stale and must be redrawn"). An entity added to the
  registry later stales no pin, but it competes in every quote, so it can refuse an older binding, which then needs a
  redraw. A registry that deletes an entity together with a projection that drops its pin is a documented trust
  point: the two files then agree, so code cannot tell the entity ever existed, and both changes are reviewed. A newer
  listed version is a notice (`newer_version`, pinned and latest), never a refusal: the pinned version is still
  drawn.
- **Check.** `python -m second_order.mechanism_graph check` builds every projection's view and prints one line per
  anchor (`<anchor> v<n>: <lines> lines (<states>); direction <levels>; <nodes> nodes`), or `<anchor>: refused:
  <why>`, then the export protection's verdict: `export: excluded (every required exclusion (4 patterns) is in the
  export manifest, and every tracked graph path (<n>) and graph-format file (<m>) is excluded)`, `export: FAIL
  (<why>)`, naming each pattern the manifest does not exclude and the first path the export would publish,
  `export: public checkout (<why>)` in a tree that tracks nothing under release/ and holds no graph content, or
  `export: refused: <why>` when git cannot run or the export tool cannot load (never a traceback). It exits 1 when an
  anchor is refused or none is found, or the protection fails or is refused. Tests: the public
  `tests/test_mechanism_graph.py`, `test_mechanism_rules.py`, `test_mechanism_bindings.py`,
  `test_mechanism_view.py` and `test_mechanism_public_checkout.py` read SYNTHETIC inputs only; the private
  `tests/test_mechanism_*_private.py` modules (graph, bindings, condition cases, view and export protection) read the
  graph content. The view's reply is captured in
  `frontend/tests/fixtures/mechanism-graph-hormuz.json` (private; `SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1` writes it;
  otherwise its bytes are compared).
- **Who may see it.** Stage 1 serves nobody. Stage 2 is a read-only page for administrators at
  `/events/mechanisms/<anchor>`, with no navigation item of its own. Client access is a separate future decision.
- **The export protection.** `mechanism_graph.GRAPH_CONTENT` lists four exclude patterns, read as the export tool
  reads them: `content/mechanism-graph/` (private), `frontend/tests/fixtures/mechanism-graph-*` (private),
  `tests/test_mechanism_*_private.py` and the prototype's folder (private; covered by the design folder's rule). The
  export manifest (release/public-export.json, private; not in the public repository) holds the first three. Every
  tracked JSON file whose version field names a graph format lies under them (a test). A graph-format file is any
  tracked file whose content in the index (what a commit publishes, even if deleted from the disk) is JSON, in UTF-8
  with or without a byte-order mark or UTF-16 with one, holding at any depth a `*_version` key that names a graph
  format; its name and extension do not matter (`second_order/mechanism_scan.py`). `hold_verdict` judges one checkout
  and never consults `main`. In a private checkout (one that tracks files under release/) it passes only when the
  manifest excludes a SYNTHETIC path under every pattern (a narrower rule does not count), every tracked graph path
  and every graph-format file; anything else fails, naming each missing pattern and the first path the export would
  publish, on any branch, with or without a local `main`. Nothing skips. A tree that tracks nothing under release/ is
  a public checkout: `public`, never `excluded`, while it holds no graph content, tracked or on the disk under a
  pattern, and a failure, naming the path, when it holds some. The private tests remove each rule from a copy of the
  manifest and see the verdict and the check command fail; refuse a SYNTHETIC staged graph JSON, view fixture and
  private test through the export tool's own `run_checks`; check that the tree the export would publish holds no
  graph path or graph-format file and that its modules import no private module; write that tree to a temporary
  folder and run its mechanism tests there, which must all run (none skipped) and never read this checkout, and see
  `public` there; and pin the Hormuz summary and the canonical SHA-256 of the registry, the index, `v1.json` and the
  fixture as reviewed at ddcbd0a1. Not caught: a copy that is not one JSON document (pasted into Python or
  JavaScript, or split into JSON lines), one in UTF-32 or in UTF-16 without a byte-order mark, a format name written
  with escaped characters, and an untracked copy outside the patterns, which no export publishes.
- **Administrator views.** GET /api/mechanism-graph/{anchor} builds a private map each time. The Hormuz screen
  shows each pinned card decision separately. Missing, unreadable or differently versioned decisions never confer
  support. A changed pin withholds the map. The browser shows direct connections, direction, evidence and questions,
  with a searchable list that includes the separate agriculture reference. Only the two defined anchors are routed.
- **Distillate.** The second screen composes existing read-only replies for event v3, the latest complete weekly
  balance and Valero. This is a contextual drawing outside the projection registry. The weekly contributions appear
  only if the accounting closes. The event, national data and issuer periods are independently identified. A possible
  transmission to company earnings remains an unreviewed hypothesis. A missing source never supplies a number.
- **Outside scope.** No read rules for chains, the thesis, the magnitudes sheet or the fuels drivers
  (stage 3); no Bagdad projection; no mapping-review ledger (a projection stays labelled AI-drawn, not reviewed). The
  historical-analogue interface is reserved, documented only, in section 13 of the design
  (docs/superpowers/specs/2026-12-13-economic-mechanism-graph-design.md (private; not in the public repository)): an
  analogue would be historical context, never evidence, and could arrive only with code that enforces its rules.
