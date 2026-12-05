"""
Verifying Supabase access tokens. Supabase Auth owns passwords and issues the
tokens (see backend/CLAUDE.md's Auth section); this API never hashes a
password or signs a token, it only checks the ones Supabase signed.

The project signs with asymmetric keys (ES256, or RS256 if configured so):
Supabase holds the private key, and the public keys are published as a JWKS.
PyJWKClient fetches that once and caches it, so verifying a token is a local
signature check, not a network call — and this API holds no secret that
could mint a token.

Supabase's legacy shared-secret scheme (HS256) is deliberately unsupported.
The algorithm allow-list below never includes it, which also blocks the
"alg confusion" attack: an HS256 token signed using the public key as if it
were the secret.
"""

import asyncio
import logging
import time
from functools import lru_cache
from typing import Any

import jwt

from app.config import get_settings

logger = logging.getLogger(__name__)

_ALGORITHMS = ["ES256", "RS256"]

# How far apart this server's clock and Supabase's may be, in seconds, for
# `iat` (issued at) and `exp`. PyJWT allows none by default, and it rejects a
# token whose `iat` is later than this server's clock. A sign-in sends its
# token here within a second of Supabase making it, so a container whose
# clock ran a little behind Supabase's rejected every new sign-in as "not
# yet valid" while older tokens passed: on 2026-12-04 every Google sign-in on
# production answered 401 from the first API deploy after 8:58 PM EST on
# Dec 3, a deploy that changed no sign-in code (KAN-1019). RFC 7519 allows "a
# small leeway, usually no more than a few minutes" for this. A minute keeps
# an expired token refused a minute after it expires.
CLOCK_LEEWAY_S = 60

# Every signed-in user's token carries this audience. An anon-key JWT carries
# none, so checking it keeps a bare anon key from passing as a session.
_AUDIENCE = "authenticated"


@lru_cache
def _jwks_client() -> jwt.PyJWKClient:
    # hardcode the path to supabase's token 
    url = f"{get_settings().supabase_auth_url}/.well-known/jwks.json"
    return jwt.PyJWKClient(url, cache_keys=True)


async def decode_access_token(token: str) -> dict[str, Any]:
    '''
    Verifies `token`'s signature, audience, issuer and expiry
    '''
    try:
        signing_key = await asyncio.to_thread(_jwks_client().get_signing_key_from_jwt, token)
    except jwt.PyJWKClientError as exc:
        # Unknown kid, or the JWKS couldn't be fetched. Either way this token
        # can't be verified, which is an invalid token to the caller.
        logger.warning("Token rejected: %s", type(exc).__name__)
        raise jwt.InvalidTokenError(str(exc)) from exc

    try:
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=_ALGORITHMS,
            audience=_AUDIENCE,
            issuer=get_settings().supabase_auth_url,
            leeway=CLOCK_LEEWAY_S,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.InvalidTokenError as exc:
        _log_rejection(token, exc)
        raise


def _log_rejection(token: str, exc: jwt.InvalidTokenError) -> None:
    '''
    Says why a token was refused, so a 401 in the deployed logs names its
    cause: every rejection answers the same "Not authenticated." (deps.py),
    and on 2026-12-04 nothing told a clock apart from a bad key. Only the
    error's class and, for a token not yet valid or expired, how many seconds
    off it is: never the token, a claim or an account id.
    '''
    off = ""
    if isinstance(exc, (jwt.ImmatureSignatureError, jwt.ExpiredSignatureError)):
        claim = "iat" if isinstance(exc, jwt.ImmatureSignatureError) else "exp"
        try:
            # Its signature passed or the error would differ; read unverified
            # only for the one number.
            value = jwt.decode(token, options={"verify_signature": False}).get(claim)
            off = f" ({claim} {float(value) - time.time():+.0f} s from this server's clock)"
        except (jwt.InvalidTokenError, TypeError, ValueError):
            pass
    logger.warning("Token rejected: %s%s", type(exc).__name__, off)
