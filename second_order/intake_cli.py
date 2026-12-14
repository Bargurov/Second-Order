"""Explicit operator actions. Status and dashboards only read private aggregates."""

from datetime import datetime, timedelta
from pathlib import Path
import json
import sys
import time

from . import intake_dashboard as dashboard, intake_pipeline as pipeline, intake_sources as sources


def add_commands(commands):
    cmd = commands.add_parser("research-intake", help="Private prospective collection outside the Desk")
    actions = cmd.add_subparsers(dest="intake_action", required=True)
    actions.add_parser("sources", help="Show the catalog and any unavailable sources")
    for action, desc in (
        ("plan", "Preview the exact subscription plan and its SHA-256 without a request"),
        ("seal", "Initialize an empty vault before the first UTC day. No network."),
        ("collect", "Request one due interval under the approved plan"),
        ("watch", "Run this approved RSS subscription in the foreground until close. Ctrl+C stops."),
        ("status", "Verify and show aggregate counts only"),
        ("dashboard", "Write a new offline HTML file containing aggregate counts only"),
        ("example", "Create an offline HTML demonstration using fictional counts"),
    ):
        p = actions.add_parser(action, help=desc)
        if action in ("plan", "seal"):
            p.add_argument(
                "--exclude-file", type=Path, help="JSON list of SHA-256 URL digests to exclude before discovery"
            )
            p.add_argument("--source", action="append", required=True, choices=sorted(sources.SOURCES))
            p.add_argument(
                "--project",
                type=Path,
                required=True,
                help="Primary repository with the Desk data to screen for prior use.",
            )
            p.add_argument("--start", required=True, help="Future YYYY-MM-DD in UTC. Fixed 30-day duration.")
            p.add_argument("--interval-minutes", type=int, default=180)
        if action not in ("plan", "example"):
            p.add_argument("--vault", type=Path, required=True)
        if action in ("seal", "collect", "watch"):
            p.add_argument("--approve-plan", required=True, help="SHA-256 shown by plan")
        if action in ("dashboard", "example"):
            p.add_argument("--out", required=True, type=Path, help="A new .html file outside the vault")


def watch(root, approval, clock=pipeline.utcnow, sleep=time.sleep):
    """No OS task or hidden service. No catch-up requests."""
    plan, records = pipeline._open(root)
    if approval != pipeline.digest(plan):
        raise ValueError("Wrong plan approval.")
    start, end = pipeline._window(plan)
    interval = timedelta(minutes=plan["interval_minutes"])
    last = next((r for r, _, _ in reversed(records) if r["kind"] == "poll"), None)
    due = datetime.fromisoformat(last["at"]) + interval if last else start
    while True:
        now = clock()
        if now >= end:
            return {"state": "window closed"}
        if now < due:
            sleep((min(due, end) - now).total_seconds())
            continue
        totals = pipeline.collect(root, approval, clock=clock)
        fields = ("runs", "feed_errors", "failed", "deferred", "incomplete")
        print(json.dumps({key: totals[key] for key in fields}), file=sys.stderr, flush=True)
        due = clock() + interval


def _example():
    return dict(
        phase="closed",
        captured=94,
        discovered=100,
        runs=240,
        incomplete=0,
        feed_errors=3,
        failed=9,
        request_errors=4,
        rights_refused=2,
        unreadable=3,
        deferred=4,
        timing=dict(known=90, on_time=82, late_discovery=5, late_capture=3),
        screen=dict(
            policy=0,
            unreproducible=0,
            date_unknown=4,
            outside_window=2,
            late=6,
            partial=5,
            rights=0,
            terms=44,
            target=4,
            exposure=4,
            uncertain=2,
            duplicate=2,
            review_pending=21,
        ),
    )


def run(args):
    action = args.intake_action
    if action == "sources":
        return {
            key: dict(label=s.label, feed=s.feed_url, lane=s.lane, enabled=s.enabled, basis=s.basis)
            for key, s in sources.SOURCES.items()
        }
    if action in ("plan", "seal"):
        exclusions = json.loads(args.exclude_file.read_text(encoding="utf-8")) if args.exclude_file else []
        config = pipeline.plan(
            args.start, args.source, args.project, interval_minutes=args.interval_minutes, exclusions=exclusions
        )
        if action == "plan":
            return {
                "plan": config,
                "sha256": pipeline.digest(config),
                "effect": "Only collect and watch request the feeds and up to 30 articles per poll. "
                "Private local storage, no model or Desk update.",
            }
        tip = pipeline.seal(args.vault, config, args.approve_plan, pipeline.utcnow())
        return {"state": "sealed", "initial_tip": tip}
    if action == "collect":
        return pipeline.collect(args.vault, args.approve_plan)
    if action == "watch":
        return watch(args.vault, args.approve_plan)
    if action == "status":
        return pipeline.status(args.vault, pipeline.utcnow())
    example = action == "example"
    if args.out.suffix.lower() != ".html" or (
        not example and args.out.resolve().is_relative_to(args.vault.resolve())
    ):
        raise ValueError("Select an HTML file outside the vault.")
    report = _example() if example else pipeline.status(args.vault, pipeline.utcnow())
    page = dashboard.render(report, synthetic=example)
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page)
    return {"state": "offline dashboard created", "synthetic": example}
