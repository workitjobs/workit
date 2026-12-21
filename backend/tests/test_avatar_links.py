"""An avatar's signed link is kept per stored path (2026-12-03, `avatars._signed_url`): Storage signs once, the same
link is given out for `SIGNED_URL_KEEP_SECONDS`, and then it is signed again. No database: Storage is a stand-in."""
import pytest

from app.routers import avatars

pytestmark = pytest.mark.anyio


class Bucket:
    def __init__(self) -> None:
        self.signed: list[str] = []
        self.down = False

    def create_signed_url(self, path, ttl):
        if self.down:
            raise RuntimeError("Storage is down")
        self.signed.append(path)
        return {"signedUrl": f"https://storage.test/{path}?token={len(self.signed)}"}

    def remove(self, paths):
        pass


class Client:
    def __init__(self, bucket: Bucket) -> None:
        self.storage = self
        self._bucket = bucket

    def from_(self, name):
        return self._bucket


@pytest.fixture
def bucket(monkeypatch):
    bucket = Bucket()
    now = [1000.0]
    monkeypatch.setattr(avatars, "get_supabase", lambda: Client(bucket))
    monkeypatch.setattr(avatars, "_clock", lambda: now[0])
    bucket.now = now
    avatars.forget()
    yield bucket
    avatars.forget()


async def test_a_link_is_given_out_again_until_its_time_and_then_signed_again(bucket):
    first = await avatars._signed_url("a/1.webp")
    bucket.now[0] += avatars.SIGNED_URL_KEEP_SECONDS - 1
    assert await avatars._signed_url("a/1.webp") == first
    assert bucket.signed == ["a/1.webp"]
    bucket.now[0] += 1  # the link has less than 10 minutes left: a page could show it past its end
    assert await avatars._signed_url("a/1.webp") != first
    assert bucket.signed == ["a/1.webp", "a/1.webp"]


async def test_a_failed_sign_keeps_nothing_and_a_removed_file_forgets_its_link(bucket):
    bucket.down = True
    assert await avatars._signed_url("a/1.webp") is None
    bucket.down = False
    first = await avatars._signed_url("a/1.webp")  # signed: the failure was not kept
    assert first is not None
    await avatars._remove_file("a/1.webp")
    assert await avatars._signed_url("a/1.webp") != first
    assert bucket.signed == ["a/1.webp", "a/1.webp"]
