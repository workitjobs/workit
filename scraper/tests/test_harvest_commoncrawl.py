"""The Common Crawl harvest retries transient failures a bounded number of times."""

import http.client
import io
import urllib.error

import pytest

import harvest_commoncrawl as harvest


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def http_error(code):
    return urllib.error.HTTPError("https://index.commoncrawl.org/", code, "error", {}, None)


@pytest.fixture
def opener(monkeypatch):
    """Serve each queued outcome in turn: bytes are a body, an exception is raised."""
    outcomes = []
    sleeps = []

    def urlopen(_request, timeout):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return Response(outcome)

    monkeypatch.setattr(harvest.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(harvest.time, "sleep", sleeps.append)
    return outcomes, sleeps


@pytest.mark.parametrize(
    "failure",
    [http_error(504), http_error(502), http.client.IncompleteRead(b"partial"), TimeoutError()],
)
def test_transient_failure_is_retried(opener, failure):
    outcomes, sleeps = opener
    outcomes += [failure, failure, b"ok"]
    assert harvest._get("https://index.commoncrawl.org/x") == b"ok"
    assert sleeps == [2.0, 4.0]


def test_range_read_retries_a_body_cut_short(opener):
    outcomes, _ = opener
    outcomes += [http.client.IncompleteRead(b"partial"), b"block"]
    assert harvest._get_range("https://data.commoncrawl.org/x", 0, 5) == b"block"


def test_retries_are_bounded(opener):
    outcomes, sleeps = opener
    outcomes += [http_error(504)] * (harvest.MAX_RETRIES + 1)
    with pytest.raises(urllib.error.HTTPError):
        harvest._get("https://index.commoncrawl.org/x")
    assert len(sleeps) == harvest.MAX_RETRIES - 1
    assert len(outcomes) == 1


def test_client_error_is_not_retried(opener):
    outcomes, sleeps = opener
    outcomes += [http_error(404), b"unused"]
    with pytest.raises(urllib.error.HTTPError):
        harvest._get("https://index.commoncrawl.org/x")
    assert sleeps == []


def test_page_cut_short_every_time_is_skipped_not_fatal(opener):
    outcomes, _ = opener
    cut = http.client.IncompleteRead(b"partial")
    outcomes += [b'{"pages": 2}'] + [cut] * harvest.MAX_RETRIES
    outcomes += [b'{"url": "https://jobs.lever.co/acme"}\n']
    assert harvest.cdx_query("CC-MAIN-2026-47", "jobs.lever.co/*") == ["https://jobs.lever.co/acme"]
