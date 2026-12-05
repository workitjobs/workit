"""
Token checks against a clock that differs from Supabase's (KAN-1019).

On 2026-12-04 every Google sign-in on production answered 401: the sign-in
sends its token here within a second of Supabase making it, and PyJWT, with
no leeway, refused a token whose `iat` was later than the container's clock.
These sign real ES256 tokens with a key made here and check them through
`decode_access_token` with only the JWKS lookup stood in.
"""

import logging
import time
from types import SimpleNamespace

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app import security
from app.main import app

pytestmark = pytest.mark.anyio

ISSUER = "https://example.supabase.co/auth/v1"
KEY = ec.generate_private_key(ec.SECP256R1())


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    client = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=KEY.public_key()))
    monkeypatch.setattr(security, "_jwks_client", lambda: client)
    monkeypatch.setattr(security, "get_settings", lambda: SimpleNamespace(supabase_auth_url=ISSUER))


def _token(*, issued: float = 0, expires: float = 3600) -> str:
    """A Supabase-shaped access token, `issued` and `expires` seconds from now."""
    now = time.time()
    claims = {
        "sub": "00000000-0000-0000-0000-000000000001",
        "aud": "authenticated",
        "iss": ISSUER,
        "iat": int(now + issued),
        "exp": int(now + expires),
        "email": "student@example.com",
    }
    return jwt.encode(claims, KEY, algorithm="ES256")


async def test_a_token_issued_a_few_seconds_ahead_of_this_clock_passes():
    claims = await security.decode_access_token(_token(issued=5))
    assert claims["sub"] == "00000000-0000-0000-0000-000000000001"


async def test_a_token_issued_well_ahead_of_this_clock_is_refused():
    with pytest.raises(jwt.ImmatureSignatureError):
        await security.decode_access_token(_token(issued=security.CLOCK_LEEWAY_S + 60))


async def test_an_expired_token_is_refused_once_past_the_leeway():
    with pytest.raises(jwt.ExpiredSignatureError):
        await security.decode_access_token(
            _token(issued=-7200, expires=-(security.CLOCK_LEEWAY_S + 60))
        )


async def test_a_rejection_logs_its_cause_and_how_far_off_but_not_the_token(caplog):
    token = _token(issued=security.CLOCK_LEEWAY_S + 60)
    with (
        caplog.at_level(logging.WARNING, logger="app.security"),
        pytest.raises(jwt.InvalidTokenError),
    ):
        await security.decode_access_token(token)
    line = caplog.text
    assert "ImmatureSignatureError" in line
    assert "iat +" in line
    assert token not in line
    assert "student@example.com" not in line
    assert "00000000-0000-0000-0000-000000000001" not in line


async def _oauth_status(token: str) -> httpx.Response:
    """The sign-in's first call (GET /auth/oauth/status), through the real app."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/auth/oauth/status", headers={"Authorization": f"Bearer {token}"})


async def test_a_new_sign_in_passes_the_status_check_on_a_server_clock_seconds_behind():
    # The 2026-12-04 case end to end in the API: a first Google sign-in's
    # token, issued a few seconds ahead of this server's clock, with no
    # account type yet. Before KAN-1019 this answered 401.
    response = await _oauth_status(_token(issued=5))
    assert response.status_code == 200
    assert response.json()["needs_account_type"] is True


async def test_with_no_leeway_the_same_sign_in_is_refused(monkeypatch):
    # What production did: the route answers 401 "Not authenticated.".
    monkeypatch.setattr(security, "CLOCK_LEEWAY_S", 0)
    response = await _oauth_status(_token(issued=5))
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated."


async def test_a_bad_signature_logs_its_cause():
    other = ec.generate_private_key(ec.SECP256R1())
    forged = jwt.encode(
        {"sub": "x", "aud": "authenticated", "iss": ISSUER, "exp": int(time.time()) + 60},
        other,
        algorithm="ES256",
    )
    with pytest.raises(jwt.InvalidSignatureError):
        await security.decode_access_token(forged)
