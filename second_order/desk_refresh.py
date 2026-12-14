"""One refresh for every connected feed (desk-refresh-0.1): the Desk's single Refresh, behind POST /api/desk/refresh.

The Event Inbox's refresh (event_inbox.refresh, the five official feeds) and the News desk's (news_feeds.refresh, the
registry's connected publisher feeds) share one usage cooldown and daily budget (usage.reserve_refresh), so a page that
called both would have the second refused. This runs both under one reservation instead, holding both existing refresh
locks (the Inbox route's and the News desk's) for its whole duration: while either refresh runs, this one is refused
(409) and requests nothing, and while this one runs, both of theirs are refused. The routes themselves are unchanged.

Order: both locks, taken without waiting (inbox, then news); in accounts mode, one reservation; the fetchers, built
now, so the operator's contact is read at the refresh and never stored here; then each inbox feed once, then each
publisher feed once, with no retry. A refusal before the first request releases what was taken (the locks; the
reservation when the fetchers cannot be built) and requests nothing. Once requests start, the reservation stands, and
it is released only when there was no source to request at all. A server without accounts has no publisher feeds: it
refreshes the inbox feeds and says so. The reply's finished_at is the Refresher's clock (the usage policy's) read after
the last feed answered; the feeds' own request records keep their modules' clock, so the two agree wherever both are
real time, as on every served instance, and differ only under a review server's set accounts clock. The contact goes
only in the fetchers' User-Agent; it is never in a reply, a record or a log.

Which account asks is settled before this runs (desk_api): in accounts mode a request that names no account is refused
by the route (428 account_binding_required), and one that names another account than the session's is refused before
any route runs (401 account_changed, auth.check_binding), so neither takes a lock, a reservation or a request.
"""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import threading
from typing import Callable

from . import accounts as acc, event_inbox, news_feeds, news_views, usage

REFRESH_VERSION = "desk-refresh-0.1"
REFRESH_HEADER = "x-second-order-desk-refresh"
RUNNING = "A refresh is already running; wait for it to finish."
PUBLISHERS_NOTE = "The publisher feeds are refreshed on a server with accounts."


@dataclass(frozen=True)
class Refresher:
    """What one Desk refresh uses, chosen at startup: the inbox cache, the inbox fetcher's factory (called at each
    refresh, so the contact is read then), the news desk (None: no publisher feeds on this server), the two existing
    refresh locks, the accounts store (None: local operator, no usage policy) and the clock the usage policy reads."""
    inbox: Path
    inbox_fetcher: Callable[[], event_inbox.FeedFetcher]
    news: news_views.Desk | None
    inbox_lock: threading.Lock
    news_lock: threading.Lock
    accounts: acc.Accounts | None
    clock: Callable[[], datetime]


class RefreshRefused(Exception):
    """The refresh did not run and requested nothing: the reply's status, code and sentence."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def refresh_all(refresher: Refresher, actor: str) -> dict:
    """The inbox feeds, then the connected publisher feeds, each once, under one reservation and both locks."""
    if not refresher.inbox_lock.acquire(blocking=False):
        raise RefreshRefused(409, "refresh_in_progress", RUNNING)
    try:
        if not refresher.news_lock.acquire(blocking=False):
            raise RefreshRefused(409, "refresh_in_progress", RUNNING)
        try:
            return _run(refresher, actor)
        finally:
            refresher.news_lock.release()
    finally:
        refresher.inbox_lock.release()


def _run(refresher: Refresher, actor: str) -> dict:
    accounts, clock, news = refresher.accounts, refresher.clock, refresher.news
    reservation = None
    if accounts is not None:  # One refresh for the whole server: the usage policy's cooldown and daily budget.
        try:
            reservation = usage.reserve_refresh(accounts, actor, clock())
        except acc.AccountsRefused as exc:
            raise RefreshRefused(409, exc.code, str(exc)) from None
    publishers = news_feeds.refreshable(news.publishers) if news is not None else []
    try:  # Both fetchers before any request, so a contact that cannot be sent stops the refresh with nothing requested.
        inbox_fetcher = refresher.inbox_fetcher()
        news_fetcher = None if news is None else \
            news.fetcher or news_feeds.fetcher_for(publishers, reader=news.contact_reader)
    except ValueError as exc:
        if reservation is not None:
            usage.release(accounts, reservation, "the refresh did not start", clock())
        raise RefreshRefused(500, "refresh_not_started", str(exc)) from None
    inbox = event_inbox.refresh(refresher.inbox, inbox_fetcher)["refreshed"]
    shown = None if news is None else news_feeds.refresh(news.feeds, news_fetcher, publishers)["refreshed"]
    finished = clock()
    if reservation is not None and not inbox and not shown:  # No source existed, so nothing was requested.
        usage.release(accounts, reservation, "no feed is connected", finished)
    return {"refresh_version": REFRESH_VERSION, "inbox": inbox, "publishers": shown,
            "publishers_note": PUBLISHERS_NOTE if news is None else None, "finished_at": acc.stamp(finished)}
