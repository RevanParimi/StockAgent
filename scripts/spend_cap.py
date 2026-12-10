"""
scripts/spend_cap.py: a paid run stops at three times its estimate (HARNESS-4;
the owner's beta grant, 9 Dec 2026).

    from scripts.spend_cap import SpendCapReached, spend_cap

    with spend_cap(model_calls=80, serper_searches=120, tavily_pages=40) as cap:
        for case in cases:
            try:
                row = work(case)
            except SpendCapReached:
                break
            if cap.stopped:      # reached in a worker thread: this row is partial
                break
            save(row)            # keep what is done as it is done
    print(cap.stopped)

Inside the block every model request of the OpenAI SDK (sync and async) and
every Serper search and Tavily page sent through `requests` is counted where it
leaves, one for each attempt, so a retry counts too, ours or the SDK's own. The
request that would pass three times its estimate is not sent: it raises
`SpendCapReached`, and from then on every paid request does, of any kind. That is
a BaseException on purpose: the product's `except Exception` around a model call
or a search must not turn the stop into one more failed call and carry on.

Until the stop, a kind with no estimate given is not counted. A run whose cost is
known per call in dollars caps itself on the dollars instead, at FACTOR times its
estimate (scripts/role_bench.py, whose cap this follows). These scripts go
through the product's own calls, which hand no price back, so they count requests.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import urlsplit

import requests
from openai._base_client import AsyncAPIClient, SyncAPIClient

FACTOR = 3
LABELS = {"model_calls": "model calls", "serper_searches": "Serper searches",
          "tavily_pages": "Tavily pages"}


class SpendCapReached(BaseException):
    """The run has spent three times its estimate: nothing more is sent."""


class SpendCap:
    def __init__(self, estimates: dict[str, int]) -> None:
        unknown = set(estimates) - set(LABELS)
        if unknown:
            raise ValueError(f"no such kind of spend: {sorted(unknown)}")
        self.estimates = dict(estimates)
        self.spent = {kind: 0 for kind in estimates}
        self.stopped = ""          # the sentence to print once the cap is reached
        self._lock = threading.Lock()

    def take(self, kind: str) -> None:
        """Count one request of `kind` about to be sent, or refuse it. Once one
        kind has reached its cap the run is over: every kind is refused."""
        with self._lock:
            if not self.stopped:
                if kind not in self.estimates:
                    return
                if self.spent[kind] < FACTOR * self.estimates[kind]:
                    self.spent[kind] += 1
                    return
                self.stopped = (f"stopped at {self.spent[kind]} {LABELS[kind]}, the cap "
                                f"({FACTOR}x the estimate of {self.estimates[kind]})")
            raise SpendCapReached(self.stopped)


def _search_kind(url: str) -> str | None:
    """Which paid search a URL is; Serper's /account (the balance) is free."""
    parts = urlsplit(str(url))
    if parts.hostname == "google.serper.dev" and parts.path != "/account":
        return "serper_searches"
    if parts.hostname == "api.tavily.com":
        return "tavily_pages"
    return None


@contextmanager
def spend_cap(**estimates: int):
    cap = SpendCap(estimates)
    # `_send_request` runs once per attempt; `request` above it holds the SDK's
    # retry loop. Private, so the SDK is pinned and the tests send through it.
    send, asend = SyncAPIClient._send_request, AsyncAPIClient._send_request
    http = requests.sessions.Session.request

    def model_request(client, *args, **kwargs):
        cap.take("model_calls")
        return send(client, *args, **kwargs)

    async def async_model_request(client, *args, **kwargs):
        cap.take("model_calls")
        return await asend(client, *args, **kwargs)

    def http_request(session, method, url, *args, **kwargs):
        kind = _search_kind(url)
        if kind:
            cap.take(kind)
        return http(session, method, url, *args, **kwargs)

    with patch.object(SyncAPIClient, "_send_request", model_request), \
         patch.object(AsyncAPIClient, "_send_request", async_model_request), \
         patch.object(requests.sessions.Session, "request", http_request):
        yield cap
