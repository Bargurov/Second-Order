"""One refresh for every connected feed (desk_refresh, POST /api/desk/refresh) on the real application, with SYNTHETIC
accounts and usage terms (account_fakes), the five Event Inbox feeds answered with SYNTHETIC entries
(market_fakes.inbox_feeds) and the publisher feeds with SYNTHETIC reports (news_desk_fakes): one click requests every
connected feed once under one reservation and says when it finished; a refusal (the cooldown, a refresh already
running, a missing header, an option, a user, a contact that cannot be sent) requests nothing; a page opened for another
administrator than the one now signed in, or a request that names no account, is refused before anything is reserved or
requested, and the Events page's refresh (POST /api/inbox/refresh) is bound the same way and shares the Desk's usage
reservation, cooldown and daily budget; the two existing refresh routes share the Desk's locks;
a server without accounts refreshes the inbox feeds only and says so; the operator's contact never reaches a reply, a
record or a log. Every request goes to a simulated network (an httpx MockTransport); nothing reaches a real feed."""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from fastapi.testclient import TestClient  # noqa: E402
from account_fakes import (ACCOUNT, ADMIN_WRITE, BASE, PASSWORDS, SESSION_WRITE, USAGE_POLICY, World,  # noqa: E402
                           bind_to, every_file)
from market_fakes import inbox_feeds  # noqa: E402
from news_desk_fakes import START, SYNTHETIC, Feeds, desk_in, trade_feeds  # noqa: E402
from second_order import accounts as acc, event_inbox, news_feeds, usage  # noqa: E402
from round_world import write_proposed_trial  # noqa: E402
from second_order.api import create_app  # noqa: E402

PATH = "/api/desk/refresh"
DESK_WRITE = {"Origin": BASE, "Content-Type": "application/json", "X-Second-Order-Desk-Refresh": "1"}
INBOX_WRITE = {"Origin": BASE, "Content-Type": "application/json", "X-Second-Order-Inbox": "1"}
CONTACT = "synthetic-operator@example.invalid"  # SYNTHETIC: with a contact the BLS, SEC and ONS feeds are requested.
SECRET = "SYNTHETIC-SECRET-contact-5e1f@example.invalid"  # A marked test value standing for the operator's contact.
NOTE = "The publisher feeds are refreshed on a server with accounts."
RUNNING = "A refresh is already running; wait for it to finish."
INBOX_URLS = [source.feed_url for source in event_inbox.SOURCES.values()]  # The order a refresh requests them in.
SECOND_ADMIN = ("admin-b", "synthetic-admin-b-pass")  # SYNTHETIC: a second administrator of the same server.


def answers() -> dict:
    """One SYNTHETIC entry on each Event Inbox feed and the SYNTHETIC trade dispute on the SYNTHETIC publishers' feeds.
    The registry's real publisher addresses get no answer: each is one failed request."""
    official = inbox_feeds(fed=[("Synthetic Fed statement", "Wed, 11 Nov 2026 19:00:00 GMT")],
                           empsit=[("Synthetic employment situation", "2026-11-06T08:30:00-05:00")],
                           cpi=[("Synthetic consumer price index", "2026-11-12T08:30:00-05:00")],
                           eia=[("Synthetic energy note", "Tue, 10 Nov 2026  09:00:00 EST")],
                           wto=[("Synthetic trade news", "Mon, 09 Nov 2026 00:00:00 GMT")])
    return {url: queue[0] for url, queue in official.items()} | trade_feeds(START)


class Network(Feeds):
    """The SYNTHETIC answers, every request's address (in ``requests``, as it is answered) and User-Agent. With
    ``hold`` it keeps the first request it receives waiting until ``go`` is set, so a test can act while a refresh
    runs."""

    def __init__(self, hold: bool = False):
        super().__init__(answers())
        self.agents: list[str] = []
        self.hold, self.arrived, self.go = hold, threading.Event(), threading.Event()

    def __call__(self, request):
        if self.hold and not self.arrived.is_set():
            self.arrived.set()
            self.go.wait(10)
        self.agents.append(request.headers.get("user-agent", ""))
        return super().__call__(request)


class Server:
    """An accounts world with SYNTHETIC usage terms (``policy``, or account_fakes' when ``terms``), and the Event
    Inbox fetcher and a news desk whose fetchers may request only their own feeds, both over one simulated network."""

    def __init__(self, test: unittest.TestCase, terms: bool = True, policy: dict | None = None, hold: bool = False,
                 contact: str | None = CONTACT, reader=lambda: (None, None)):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.world = World(Path(folder.name))
        if terms:
            self.world.usage_terms(policy)
        self.network = Network(hold)
        desk = desk_in(self.world.root)
        self.publishers = news_feeds.refreshable(desk.publishers)
        self.publisher_urls = [publisher.feed.feed_url for publisher in self.publishers]
        self.desk = replace(desk, fetcher=news_feeds.fetcher_for(self.publishers, self.network.transport(), contact))
        self.feeds = event_inbox.FeedFetcher(contact, self.network.transport())
        self.reader = reader

    def app(self, accounts: bool = True, **options):
        options = {"feeds": self.feeds, "desk": self.desk, "contact_reader": self.reader} | options
        if accounts:
            return self.world.app(**options)
        root = self.world.root
        return create_app(root / "no-dossiers", None, root / "prepared-drafts", root / "reviews", root / "intake",
                          root / "attempts", inbox=root / "event-inbox", manual_events_dir=root / "manual-events",
                          event_follow_ups_dir=root / "event-follow-ups",
                          round_notes_dir=root / "release-rounds",
                          round_trial=write_proposed_trial(root / "proposed-trial.json"), **options)

    def used(self) -> int:
        """Today's counted feed refreshes (a released reservation is not counted)."""
        return usage.overview(self.world.accounts, self.world.root / "intake",
                              self.world.clock())["server"]["refreshes"]["used"]

    def reserved(self) -> int:
        """Every feed-refresh reservation ever taken, released or not."""
        with self.world.accounts.reading() as connection:
            return connection.execute("SELECT COUNT(*) FROM usage_events WHERE operation = 'refresh'").fetchone()[0]

    def reservers(self) -> list[str]:
        """Who took each feed-refresh reservation, oldest first: the Desk's and the Events page's share one kind."""
        with self.world.accounts.reading() as connection:
            return [row["user_id"] for row in connection.execute(
                "SELECT user_id FROM usage_events WHERE operation = 'refresh' ORDER BY event_id")]

    def second_admin(self) -> str:
        """A second SYNTHETIC administrator's user_id."""
        username, password = SECOND_ADMIN
        return acc.create_user(self.world.accounts, username, f"{username} (synthetic)", "admin", password,
                               "test-setup", self.world.clock())["user_id"]

    def holding(self, name: str) -> list[str]:
        """The written files whose bytes hold ``name``."""
        return [path for path, data in every_file(self.world.root).items() if name.encode() in data]


def signed_in(client: TestClient, username: str = "admin") -> TestClient:
    reply = client.post("/api/session/login", headers=SESSION_WRITE,
                        json={"username": username, "password": PASSWORDS[username]})
    assert reply.status_code == 200, reply.text
    bind_to(client, reply)
    return client


def in_background(post) -> tuple[threading.Thread, dict]:
    done: dict = {}
    worker = threading.Thread(target=lambda: done.update(reply=post()))
    worker.start()
    return worker, done


class DeskRefresh(unittest.TestCase):
    def test_one_click_requests_every_connected_feed_once_under_one_reservation(self):
        server = Server(self)
        with TestClient(server.app(), base_url=BASE) as client:
            reply = signed_in(client).post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual(reply.status_code, 200, reply.text)
        # The inbox feeds, then the publisher feeds: each once, no other address.
        self.assertEqual(server.network.requests, INBOX_URLS + server.publisher_urls)
        self.assertEqual((server.used(), server.reserved()), (1, 1))
        body = reply.json()
        self.assertEqual(set(body), {"refresh_version", "inbox", "publishers", "publishers_note", "finished_at"})
        self.assertEqual((body["refresh_version"], body["publishers_note"]), ("desk-refresh-0.1", None))
        self.assertEqual(body["finished_at"], acc.stamp(server.world.clock()))  # The server's clock as it finished.
        self.assertEqual([(row["source"], row["outcome"]) for row in body["inbox"]],
                         [(key, "ok") for key in event_inbox.SOURCES])
        self.assertEqual([row["source"] for row in body["publishers"]], [row.key for row in server.publishers])
        outcomes = {row["source"]: row["outcome"] for row in body["publishers"]}
        self.assertEqual({outcomes[key] for key in SYNTHETIC}, {"ok"})
        self.assertEqual(outcomes["techcrunch"], "failed")  # The simulated network answers only SYNTHETIC feeds.

    def test_the_finish_time_is_read_after_the_last_feed(self):
        server = Server(self)

        class Late(Network):  # Each request takes a SYNTHETIC minute on the server's clock.
            def __call__(self, request):
                server.world.clock.advance(minutes=1)
                return super().__call__(request)
        server.network.__class__ = Late
        with TestClient(server.app(), base_url=BASE) as client:
            started = server.world.clock()
            reply = signed_in(client).post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual(reply.status_code, 200, reply.text)
        minutes = len(INBOX_URLS + server.publisher_urls)
        self.assertEqual(reply.json()["finished_at"], acc.stamp(started + timedelta(minutes=minutes)))

    def test_a_page_left_open_for_another_administrator_is_refused_before_anything_is_reserved(self):
        server = Server(self)
        other = server.second_admin()
        with TestClient(server.app(), base_url=BASE) as client:
            first = signed_in(client).headers[ACCOUNT]  # The first page, opened for admin, names admin.
            # Another tab of the same browser (one cookie for both) signs out and signs in as the second administrator;
            # the first page stays open and still names admin.
            self.assertEqual(client.post("/api/session/logout", headers=SESSION_WRITE).status_code, 200)
            username, password = SECOND_ADMIN
            login = client.post("/api/session/login", headers=SESSION_WRITE,
                                json={"username": username, "password": password})
            self.assertEqual((login.status_code, login.json()["user"]["user_id"]), (200, other))
            stale = client.post(PATH, headers=DESK_WRITE, json={})
            del client.headers[ACCOUNT]
            unbound = client.post(PATH, headers=DESK_WRITE, json={})  # A request that names no account.
            # A header that is empty, or sent twice (even naming the account signed in), names no single account.
            empty = client.post(PATH, headers={**DESK_WRITE, ACCOUNT: ""}, json={})
            twice = client.post(PATH, headers=[*DESK_WRITE.items(), (ACCOUNT, other), (ACCOUNT, other)], json={})
            refused = (list(server.network.requests), server.reserved())
            client.headers[ACCOUNT] = other  # The page read again: now opened for the second administrator.
            right = client.post(PATH, headers=DESK_WRITE, json={})
        self.assertNotEqual(first, other)
        self.assertEqual((stale.status_code, stale.json()["code"]), (401, "account_changed"))
        self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"))
        self.assertEqual([(reply.status_code, reply.json()["code"]) for reply in (empty, twice)],
                         [(401, "account_changed")] * 2)
        self.assertEqual(refused, ([], 0))  # Nothing requested, nothing reserved (not even reserved and released).
        self.assertEqual(right.status_code, 200, right.text)
        self.assertEqual(server.network.requests, INBOX_URLS + server.publisher_urls)
        self.assertEqual((server.reserved(), server.used()), (1, 1))  # One reservation, and it stands.
        self.assertEqual(server.reservers(), [other])

    def test_an_events_page_left_open_for_another_administrator_is_refused_the_same_way(self):
        server = Server(self, policy={**USAGE_POLICY, "server": {**USAGE_POLICY["server"], "refreshes_per_day": 2,
                                                                 "refresh_cooldown_seconds": 60}})
        other = server.second_admin()
        events = "/api/inbox/refresh"
        with TestClient(server.app(), base_url=BASE) as client:
            signed_in(client)  # The Events page, opened for admin, names admin.
            self.assertEqual(client.post("/api/session/logout", headers=SESSION_WRITE).status_code, 200)
            username, password = SECOND_ADMIN
            login = client.post("/api/session/login", headers=SESSION_WRITE,
                                json={"username": username, "password": password})
            self.assertEqual(login.status_code, 200)
            stale = client.post(events, headers=INBOX_WRITE, json={})
            del client.headers[ACCOUNT]
            unbound = client.post(events, headers=INBOX_WRITE, json={})
            empty = client.post(events, headers={**INBOX_WRITE, ACCOUNT: ""}, json={})
            twice = client.post(events, headers=[*INBOX_WRITE.items(), (ACCOUNT, other), (ACCOUNT, other)], json={})
            refused = (list(server.network.requests), server.reserved())
            client.headers[ACCOUNT] = other  # The page read again: now opened for the second administrator.
            right = client.post(events, headers=INBOX_WRITE, json={})
            after_events = (list(server.network.requests), server.reserved())
            # One quota for both buttons: the Desk's Refresh waits the cooldown the Events refresh started ...
            desk_early = client.post(PATH, headers=DESK_WRITE, json={})
            server.world.clock.advance(seconds=61)
            desk = client.post(PATH, headers=DESK_WRITE, json={})
            server.world.clock.advance(seconds=61)
            # ... and the day's budget of two is spent by one of each, so the Events refresh is refused.
            events_spent = client.post(events, headers=INBOX_WRITE, json={})
        self.assertEqual([(reply.status_code, reply.json()["code"]) for reply in (stale, empty, twice)],
                         [(401, "account_changed")] * 3)
        self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"))
        self.assertEqual(refused, ([], 0))  # Nothing requested, nothing reserved (not even reserved and released).
        self.assertEqual(right.status_code, 200, right.text)
        self.assertEqual(after_events, (INBOX_URLS, 1))
        self.assertEqual((desk_early.status_code, desk_early.json()["code"]), (409, "refresh_cooldown"))
        self.assertEqual(desk.status_code, 200, desk.text)
        self.assertEqual((events_spent.status_code, events_spent.json()["detail"]),
                         (409, "Today's 2 feed refreshes are used. Nothing was requested."))
        self.assertEqual(server.network.requests, INBOX_URLS + INBOX_URLS + server.publisher_urls)
        self.assertEqual((server.reserved(), server.used(), server.reservers()), (2, 2, [other, other]))

    def test_a_second_click_inside_the_cooldown_requests_nothing(self):
        server = Server(self, policy={**USAGE_POLICY, "server": {**USAGE_POLICY["server"],
                                                                 "refresh_cooldown_seconds": 60}})
        with TestClient(server.app(), base_url=BASE) as client:
            signed_in(client)
            first = client.post(PATH, headers=DESK_WRITE, json={})
            first_count = len(server.network.requests)
            server.world.clock.advance(seconds=59)
            second = client.post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json(), {"detail": "The feeds were refreshed recently; the next refresh is allowed in 1 "
                                                   "seconds. Nothing was requested.", "code": "refresh_cooldown"})
        self.assertEqual(len(server.network.requests), first_count)
        self.assertEqual(server.used(), 1)

    def test_a_running_inbox_refresh_makes_the_desk_refresh_409_with_nothing_requested(self):
        server = Server(self, hold=True)
        with TestClient(server.app(), base_url=BASE) as client:
            signed_in(client)
            worker, inbox = in_background(lambda: client.post("/api/inbox/refresh", headers=INBOX_WRITE, json={}))
            try:
                self.assertTrue(server.network.arrived.wait(10))
                refused = client.post(PATH, headers=DESK_WRITE, json={})
                self.assertEqual(server.network.requests, [])  # Only the Inbox's held request has arrived.
            finally:
                server.network.go.set()
                worker.join(10)
        self.assertEqual((refused.status_code, refused.json()), (409, {"detail": RUNNING, "code": "refresh_in_progress"}))
        self.assertEqual(inbox["reply"].status_code, 200)
        self.assertEqual(server.network.requests, INBOX_URLS)  # The Inbox's own refresh; nothing for the Desk's.
        self.assertEqual(server.used(), 1)

    def test_a_running_publisher_refresh_does_the_same(self):
        server = Server(self, hold=True)
        with TestClient(server.app(), base_url=BASE) as client:
            signed_in(client)
            worker, news = in_background(lambda: client.post("/api/admin/news/feeds/refresh", headers=ADMIN_WRITE,
                                                             json={}))
            try:
                self.assertTrue(server.network.arrived.wait(10))
                refused = client.post(PATH, headers=DESK_WRITE, json={})
                self.assertEqual(server.network.requests, [])
                # The Desk's refresh let go of the inbox lock it had taken: the Inbox's own refresh runs meanwhile.
                inbox = client.post("/api/inbox/refresh", headers=INBOX_WRITE, json={})
            finally:
                server.network.go.set()
                worker.join(10)
        self.assertEqual((refused.status_code, refused.json()), (409, {"detail": RUNNING, "code": "refresh_in_progress"}))
        self.assertEqual((inbox.status_code, news["reply"].status_code), (200, 200))
        self.assertEqual(server.network.requests, INBOX_URLS + server.publisher_urls)
        self.assertEqual(server.used(), 2)  # The News desk's refresh and the Inbox's; none for the Desk's.

    def test_the_existing_routes_share_the_locks(self):
        server = Server(self, hold=True)
        with TestClient(server.app(), base_url=BASE) as client:
            signed_in(client)
            worker, desk = in_background(lambda: client.post(PATH, headers=DESK_WRITE, json={}))
            try:
                self.assertTrue(server.network.arrived.wait(10))  # The Desk's refresh holds both locks.
                inbox = client.post("/api/inbox/refresh", headers=INBOX_WRITE, json={})
                news = client.post("/api/admin/news/feeds/refresh", headers=ADMIN_WRITE, json={})
                self.assertEqual(server.network.requests, [])
            finally:
                server.network.go.set()
                worker.join(10)
        self.assertEqual((inbox.status_code, inbox.json()["detail"]),
                         (409, "A refresh is already running; wait for it to finish"))
        self.assertEqual((news.status_code, news.json()["code"]), (409, "refresh_in_progress"))
        self.assertEqual(desk["reply"].status_code, 200, desk["reply"].text)
        self.assertEqual(server.network.requests, INBOX_URLS + server.publisher_urls)
        self.assertEqual(server.used(), 1)

    def test_local_operator_mode_refreshes_the_inbox_and_says_so(self):
        server = Server(self)
        with TestClient(server.app(accounts=False), base_url=BASE) as client:
            reply = client.post(PATH, headers=DESK_WRITE, json={})  # No account to name: none is needed.
            requested = list(server.network.requests)
            events = client.post("/api/inbox/refresh", headers=INBOX_WRITE, json={})  # Nor for the Events refresh.
        self.assertEqual(reply.status_code, 200, reply.text)
        body = reply.json()
        self.assertIsNone(body["publishers"])
        self.assertEqual(body["publishers_note"], NOTE)
        self.assertEqual([row["outcome"] for row in body["inbox"]], ["ok"] * 5)
        self.assertRegex(body["finished_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?\+00:00$")
        self.assertEqual(requested, INBOX_URLS)  # The desk given has publisher feeds; none is requested.
        self.assertEqual(events.status_code, 200, events.text)
        self.assertEqual(server.network.requests, INBOX_URLS + INBOX_URLS)

    def test_a_missing_header_an_option_or_a_user_session_is_refused(self):
        server = Server(self)
        app = server.app()
        unheaded = {key: value for key, value in DESK_WRITE.items() if key != "X-Second-Order-Desk-Refresh"}
        with TestClient(app, base_url=BASE) as client:
            signed_out = client.post(PATH, headers=DESK_WRITE, json={})
            signed_in(client)
            refused = [client.post(PATH, headers=unheaded, json={}),
                       client.post(PATH, headers={**DESK_WRITE, "Origin": "https://evil.example"}, json={}),
                       client.post(PATH, headers={**DESK_WRITE, "Content-Type": "text/plain"}, content=b"{}"),
                       client.post(PATH, headers=DESK_WRITE, json={"publishers": False}),
                       client.post(PATH, headers=DESK_WRITE, content=b"[]"),
                       client.post(PATH, headers=DESK_WRITE, content=b"not json"),
                       client.post(PATH, headers=DESK_WRITE, content=b"{" + b" " * 70 + b"}"),
                       client.get(PATH)]
        with TestClient(app, base_url=BASE) as client:
            user = signed_in(client, "reader-a").post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual([reply.status_code for reply in refused], [403, 403, 415, 422, 422, 422, 413, 404])
        self.assertEqual(refused[0].json()["detail"], "The desk refreshes action header is missing")
        self.assertEqual(refused[3].json()["detail"], "A refresh takes no options; send an empty JSON object")
        self.assertEqual((signed_out.status_code, user.status_code), (401, 403))
        self.assertEqual(server.network.requests, [])
        self.assertEqual(server.used(), 0)
        bare = Server(self, terms=False)  # No usage policy: refused before anything is requested.
        with TestClient(bare.app(), base_url=BASE) as client:
            no_policy = signed_in(client).post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual((no_policy.status_code, no_policy.json()["code"]), (409, "no_usage_policy"))
        self.assertEqual(bare.network.requests, [])

    def test_the_contact_never_appears_in_the_reply_or_a_record(self):
        server = Server(self, contact=SECRET, reader=lambda: (SECRET, "process"))
        with TestClient(server.app(), base_url=BASE) as client:
            signed_in(client)
            with self.assertLogs(level="DEBUG") as logs:
                reply = client.post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual(reply.status_code, 200, reply.text)
        # The contact was in play: it went in the User-Agent of every request, as the feeds' fair-access rules ask.
        self.assertEqual(len(server.network.agents), len(INBOX_URLS + server.publisher_urls))
        self.assertTrue(all(SECRET in agent for agent in server.network.agents))
        self.assertNotIn(SECRET, reply.text)
        self.assertNotIn(SECRET, "\n".join(logs.output))
        self.assertTrue(every_file(server.world.root))
        self.assertEqual(server.holding(SECRET), [])

    def test_a_contact_that_cannot_be_sent_stops_the_refresh_before_any_request(self):
        reads: list[int] = []

        def reader():
            reads.append(1)
            return f"{SECRET}\nsecond line", "process"
        server = Server(self, reader=reader)
        with patch("socket.create_connection", side_effect=AssertionError), \
                patch("socket.getaddrinfo", side_effect=AssertionError):  # The real network, were it ever reached.
            with TestClient(server.app(feeds=None), base_url=BASE) as client:
                signed_in(client)
                read_before = len(reads)
                reply = client.post(PATH, headers=DESK_WRITE, json={})
        self.assertEqual((read_before, len(reads)), (0, 1))  # The contact is read when the refresh starts.
        self.assertEqual((reply.status_code, reply.json()["detail"]),
                         (500, "SECOND_ORDER_FEED_CONTACT must be one line of printable text, at most 200 characters"))
        self.assertNotIn(SECRET, reply.text)
        self.assertEqual(server.network.requests, [])
        self.assertEqual(server.used(), 0)  # The reservation was released: nothing was requested.
        with server.world.accounts.reading() as connection:
            released = [row["reason"] for row in connection.execute("SELECT reason FROM usage_releases")]
        self.assertEqual(released, ["the refresh did not start"])
        self.assertEqual(server.holding(SECRET), [])


if __name__ == "__main__":
    unittest.main()
