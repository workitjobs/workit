"""
`/health` answers with the container's clock, and `clock_check` turns it into
an offset (KAN-1027): the clock a token check reads, which Cloudflare's own
`Date` header does not show.
"""

import io
import json
import time

import httpx
import pytest

from app.main import app
from app.scripts import clock_check

pytestmark = pytest.mark.anyio


async def test_health_answers_with_this_servers_clock():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        before = time.time()
        response = await client.get("/health")
        after = time.time()
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "ok"
    assert before - 0.01 <= body["server_time"] <= after + 0.01


class _Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_a_server_30_seconds_behind_reads_as_minus_30(monkeypatch):
    monkeypatch.setattr(
        clock_check.urllib.request,
        "urlopen",
        lambda request, timeout: _Reply(json.dumps({"server_time": time.time() - 30}).encode()),
    )
    offset, trip = clock_check.sample("http://example.test/health")
    assert -30.5 < offset < -29.5
    assert trip >= 0


def test_an_api_without_server_time_says_so(monkeypatch):
    monkeypatch.setattr(
        clock_check.urllib.request,
        "urlopen",
        lambda request, timeout: _Reply(json.dumps({"status": "ok"}).encode()),
    )
    with pytest.raises(SystemExit, match="no server_time"):
        clock_check.sample("http://example.test/health")
