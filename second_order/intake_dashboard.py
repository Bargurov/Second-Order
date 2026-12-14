"""Offline intake report. Only validated counts and fixed labels reach the HTML."""

_PHASES = {"scheduled": "Collection scheduled", "open": "Collection open", "closed": "Collection closed"}
_ATTEMPTS = {"failed": "Article failures", "feed_errors": "Feed errors", "deferred": "Deferred attempts"}
_FAILURES = {"rights_refused": "Rights refused", "unreadable": "Unreadable", "request_errors": "Request errors"}
_TIMING = {"on_time": "On time", "late_discovery": "Late discovery", "late_capture": "Late capture"}
_REASONS = {
    "policy": "Policy documents",
    "unreproducible": "Extraction could not be reproduced",
    "date_unknown": "Publication date unknown",
    "outside_window": "Outside the collection window",
    "late": "Captured late",
    "partial": "Partial text",
    "rights": "Rights unresolved on recheck",
    "terms": "Required terms missing",
    "target": "Target mentioned",
    "exposure": "Prior exposure found",
    "uncertain": "Exposure check inconclusive",
    "duplicate": "Duplicate",
}
_INVALID = "Invalid intake totals."


def _counts(data: dict, fields: tuple[str, ...]) -> dict[str, int]:
    if type(data) is not dict:
        raise ValueError(_INVALID)
    values = {key: data.get(key) for key in fields}
    if any(type(value) is not int or value < 0 for value in values.values()):
        raise ValueError(_INVALID)
    return values


def _screen(data: dict, captured: int) -> str:
    counts = _counts(data, (*_REASONS, "review_pending"))
    if sum(counts.values()) != captured:
        raise ValueError(_INVALID)
    rows = []
    for key, label in _REASONS.items():
        count = counts[key]
        size = 100 * count / captured if captured else 0
        rows.append(
            f'<div><dt>{label}</dt><dd><i aria-hidden="true" style="--size:{size:.2f}%"></i>{count:,}</dd></div>'
        )
    return f"""
    <section class="screen">
      <div class="heading"><h2>Screening summary</h2><p>Each captured item appears once.</p></div>
      <div class="review">
        <strong>{counts["review_pending"]:,}</strong>
        <div><h3>Awaiting human review</h3>
          <p>A reviewer must decide whether each item fits the topic. Eligibility remains unconfirmed.</p>
        </div>
      </div>
      <dl class="reasons">{"".join(rows)}</dl>
    </section>"""


def _timing(data: dict, captured: int) -> str:
    counts = _counts(data, ("known", *_TIMING))
    known = counts.pop("known")
    if sum(counts.values()) != known or known > captured:
        raise ValueError(_INVALID)
    if not known:
        return '<p class="held">No comparable publication dates for timing.</p>'
    bars = "".join(f'<i style="flex:{value}"></i>' for value in counts.values())
    labels = "".join(f"<div><dt>{label}</dt><dd>{counts[key]:,}</dd></div>" for key, label in _TIMING.items())
    return f"""
    <section class="timing">
      <h2>Capture timing</h2>
      <p>Of the items with comparable dates, {counts["on_time"]:,} of {known:,} were captured on publication day (UTC).</p>
      <div aria-hidden="true">{bars}</div>
      <dl>{labels}</dl>
      <p>Late discovery means the item first appeared in collection after publication day.
         Late capture means discovery was on time but storage came later.</p>
    </section>"""


def render(aggregates: dict, *, synthetic: bool = False) -> str:
    """Return one static snapshot. Ignore any screening data before close."""
    values = _counts(aggregates, ("captured", "discovered", "runs", "incomplete", *_ATTEMPTS))
    phase = aggregates.get("phase")
    if type(phase) is not str or phase not in _PHASES or type(synthetic) is not bool:
        raise ValueError(_INVALID)
    captured, discovered = values["captured"], values["discovered"]
    if captured > discovered or values["incomplete"] > values["runs"]:
        raise ValueError(_INVALID)
    if phase == "closed":
        screen = _screen(aggregates.get("screen"), captured)
        if "timing" in aggregates:
            screen += _timing(aggregates["timing"], captured)
    else:
        screen = '<p class="held">Screening counts stay hidden until the collection window closes.</p>'
    stamp = '<b class="stamp">Synthetic data</b>' if synthetic else ""
    attempts = "".join(f"<div><dt>{label}</dt><dd>{values[key]:,}</dd></div>" for key, label in _ATTEMPTS.items())
    if any(key in aggregates for key in _FAILURES):
        failures = _counts(aggregates, tuple(_FAILURES))
        if sum(failures.values()) != values["failed"]:
            raise ValueError(_INVALID)
        detail = " · ".join(f"{label} {failures[key]:,}" for key, label in _FAILURES.items())
        attempts += f'<div class="detail"><dt>Article failures by cause</dt><dd>{detail}</dd></div>'
    share = 100 * captured / discovered if discovered else 0
    coverage = f"{share:.1f}% captured" if discovered else "No items discovered"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Research intake · Second Order</title>
  <style>{_STYLE}</style>
</head>
<body>
  <header><div><em>Second Order</em><span>Research</span></div>{stamp}</header>
  <main>
    <div class="heading title"><h1>Research intake</h1><b class="phase">{_PHASES[phase]}</b></div>
    <div class="summary">
      <section class="capture">
        <h2>Items captured</h2>
        <div class="figures"><strong>{captured:,}</strong><span>of {discovered:,} discovered</span></div>
        <div class="track" aria-hidden="true"><div style="width:{share:.2f}%"></div></div>
        <b>{coverage}</b>
        <p>Discovery counts distinct items. Captures include full and partial text.</p>
      </section>
      <section class="activity">
        <h2>Collection activity</h2>
        <dl class="runs">
          <div><dt>Total runs</dt><dd>{values["runs"]:,}</dd></div>
          <div><dt>Incomplete runs</dt><dd>{values["incomplete"]:,}</dd></div>
        </dl>
        <dl class="attempts">{attempts}</dl>
        <p>Attempts can repeat for the same item or feed.</p>
      </section>
    </div>
    {screen}
  </main>
  <footer>Operations only <span>Offline snapshot</span></footer>
</body>
</html>
"""


_STYLE = """
:root {
  --ink:#1c1b18; --muted:#59554c; --rule:#d9d1c0; --accent:#1d4b5b;
  --serif:"Newsreader","Iowan Old Style","Palatino Linotype",Georgia,serif;
  --mono:"IBM Plex Mono","Cascadia Mono",Consolas,ui-monospace,monospace;
}
* { box-sizing:border-box }
body {
  margin:0 auto; padding:0 clamp(16px,4vw,44px); max-width:1160px;
  background:#f4f0e6; color:var(--ink); font:15px/1.5 "Instrument Sans","Segoe UI",system-ui,sans-serif;
  font-variant-numeric:tabular-nums; overflow-wrap:anywhere
}
h1,h2,h3,p,dl,dd { margin:0 }
h1,h2,h3,strong,em { font:400 30px/1.08 var(--serif); letter-spacing:-.02em }
h1 { font-size:clamp(40px,5vw,64px); letter-spacing:-.04em }
h2 { font-size:clamp(25px,3vw,31px) }
h3 { font-size:24px }
p { color:var(--muted); font-size:14px }
header,footer,.heading,.figures,.review,.attempts div,.reasons div,.reasons dd {
  display:flex; align-items:center; justify-content:space-between; gap:10px 18px
}
header,footer,.heading,.figures { flex-wrap:wrap }
header { padding:20px 0 16px; border-bottom:1px solid var(--ink) }
em { font-size:23px; font-style:italic }
header span,.stamp,footer,.phase,.capture h2,.runs dt {
  font:500 12px/1.4 var(--mono); text-transform:uppercase; letter-spacing:.12em
}
header span { margin-left:14px; padding-left:14px; border-left:1px solid #b8ad95; color:var(--muted) }
.stamp { padding:4px 8px; color:#96301e; border:1px solid; outline:1px solid; outline-offset:2px }
.title { margin:clamp(24px,4vw,44px) 0 26px }
.phase { display:flex; align-items:center; gap:9px; color:var(--accent); font-size:12px }
.phase::before { content:""; width:8px; height:8px; background:currentColor; border-radius:50% }
.summary,.runs,.reasons { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)) }
.summary { border:1px solid var(--rule); background:#fbf9f3 }
.summary section { padding:clamp(22px,3vw,36px) }
.capture { background:var(--accent); color:#fbf9f3; display:flex; flex-direction:column; justify-content:center }
.capture h2 { font-size:13px }
.figures { justify-content:flex-start; align-items:baseline; margin:20px 0 }
.figures strong { font-size:clamp(64px,8vw,104px); line-height:1; letter-spacing:-.05em }
.figures span { font:italic 22px/1.2 var(--serif) }
.track { height:12px; background:repeating-linear-gradient(115deg,#4b6c76 0 2px,transparent 2px 5px) }
.track div { height:100%; background:#e6c77b }
.capture b { margin:12px 0 22px; color:#f2d790; font:500 14px/1.4 var(--mono) }
.capture p { color:#dde8e8; max-width:42ch }
.runs { margin:21px 0 12px; color:var(--muted) }
.runs div + div { padding-left:18px; border-left:1px solid var(--rule) }
.runs dd { margin-top:4px; font:400 35px/1.1 var(--serif); color:var(--ink) }
.attempts div,.reasons div { padding:8px 0; border-top:1px solid var(--rule) }
.attempts dd,.reasons dd { font:500 15px/1.3 var(--mono) }
.attempts .detail { display:block; padding-bottom:0; color:var(--muted); font-size:13px }
.detail dt { font-weight:600 }
.detail dd { font:inherit }
.activity p { margin-top:8px; font-size:13px }
.held { border-left:3px solid #b8ad95; margin:32px 0; padding:5px 16px }
.screen { margin-top:36px }
.review { background:#dde8e8; color:var(--accent); margin:18px 0 24px; padding:20px 24px; justify-content:flex-start }
.review strong { font-size:50px; flex:none; white-space:nowrap }
.review p { margin-top:4px; color:#354f58 }
.reasons { column-gap:40px; grid-template-rows:repeat(6,auto); grid-auto-flow:column }
.reasons div { padding-block:11px }
.reasons i { width:clamp(54px,7vw,90px); height:6px; background:linear-gradient(to right,var(--accent) var(--size),#e3dccd var(--size)) }
.timing { border-top:1px solid var(--rule); margin-top:22px; padding-top:26px }
.timing p { margin-top:10px }
.timing > div { display:flex; height:12px; margin:20px 0 14px }
.timing dl,.timing dl div { display:flex; flex-wrap:wrap; gap:8px 22px }
.timing dl div { gap:8px }
.timing dd { font-weight:600 }
.timing dt::before { content:""; display:inline-block; width:10px; height:10px; margin-right:8px }
.timing i:first-child,.timing dl div:first-child dt::before { background:var(--accent) }
.timing i:nth-child(2),.timing dl div:nth-child(2) dt::before { background:#af8325 }
.timing i:last-child,.timing dl div:last-child dt::before { background:#96301e }
footer { margin-top:34px; border-top:1px solid var(--ink); padding:16px 0 26px; color:var(--muted) }
@media(max-width:760px) {
  .summary,.reasons { grid-template-columns:1fr }
  .reasons { grid-auto-flow:row; grid-template-rows:auto }
  .title { gap:16px; margin-bottom:20px }
  .review { align-items:flex-start; padding:18px }
  .review strong { font-size:40px }
  .reasons div,.reasons dd { gap:10px }
  .reasons dt { font-size:14px }
  .figures { margin:16px 0; gap:6px 12px }
  .capture b { margin-bottom:14px }
  header span { display:none }
  .stamp,footer { font-size:12px; letter-spacing:.06em }
}
@media print {
  body { print-color-adjust:exact }
  .review,.reasons div,.summary { break-inside:avoid }
}
"""
