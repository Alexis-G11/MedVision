"""Supabase access-token verification.

The frontend signs users in with Supabase Auth and sends the session's access
token as ``Authorization: Bearer <jwt>``. We verify it here:

* Projects using asymmetric JWT signing keys (the current Supabase default) are
  verified against the project's public JWKS endpoint. No secret is needed.
* Projects still on the legacy shared secret (HS256) are verified with
  ``SUPABASE_JWT_SECRET``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: str
    email: str | None
    full_name: str | None = None


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)


def decode_token(token: str, settings: Settings) -> dict:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise _unauthorized("Malformed access token.") from exc

    alg = header.get("alg", "")
    options = {"require": ["exp", "sub"]}
    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise _unauthorized("This token type requires SUPABASE_JWT_SECRET on the server.")
            key: object = settings.supabase_jwt_secret
        else:
            key = _jwks_client(settings.jwks_url).get_signing_key_from_jwt(token).key
        return jwt.decode(
            token,
            key,  # type: ignore[arg-type]
            algorithms=[alg] if alg in {"HS256", "RS256", "ES256", "EdDSA"} else ["RS256"],
            audience=settings.supabase_jwt_audience,
            issuer=settings.jwt_issuer,
            options=options,
            leeway=30,
        )
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Your session has expired. Sign in again.") from exc
    except jwt.PyJWKClientError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Could not reach the auth key service.") from exc
    except jwt.PyJWTError as exc:
        raise _unauthorized("Invalid access token.") from exc


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Sign in to continue.")
    claims = decode_token(credentials.credentials, settings)
    if claims.get("role") not in (None, "authenticated"):
        raise _unauthorized("This token cannot be used for user requests.")
    metadata = claims.get("user_metadata") or {}
    return CurrentUser(id=str(claims["sub"]), email=claims.get("email"), full_name=metadata.get("full_name"))
