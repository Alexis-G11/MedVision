"""Shared FastAPI dependencies and small helpers."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, status

from .auth import CurrentUser, get_current_user
from .ml.registry import ModelRegistry
from .services.database import Database
from .services.storage import Storage

log = logging.getLogger(__name__)


def get_db(request: Request) -> Database:
    db = getattr(request.app.state, "db", None)
    if db is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The backend is not connected to Supabase. Set SUPABASE_URL and SUPABASE_SECRET_KEY.",
        )
    return db


def get_storage(request: Request) -> Storage:
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Image storage is not configured.")
    return storage


def get_registry(request: Request) -> ModelRegistry:
    return request.app.state.registry


class RateLimiter:
    """Sliding-window limiter, per process. Put a gateway limiter in front for multi-instance deployments."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def check(self, bucket: str, key: str, per_minute: int) -> None:
        now = time.monotonic()
        window = self._hits[(bucket, key)]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= per_minute:
            retry = int(60 - (now - window[0])) + 1
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Too many requests. Try again in {retry} seconds.",
                headers={"Retry-After": str(retry)},
            )
        window.append(now)


rate_limiter = RateLimiter()


async def audit(db: Database, user: CurrentUser, action: str, entity: str, entity_id: str | None, meta: dict | None = None) -> None:
    try:
        await db.insert(
            "audit_events",
            {"user_id": user.id, "action": action, "entity": entity, "entity_id": entity_id, "meta": meta or {}},
        )
    except Exception:  # auditing must never break the request
        log.warning("Audit write failed for %s %s", action, entity_id)


async def notify(db: Database, user_id: str, kind: str, title: str, body: str | None = None, link: str | None = None) -> None:
    try:
        await db.insert("notifications", {"user_id": user_id, "kind": kind, "title": title, "body": body, "link": link})
    except Exception:
        log.warning("Notification write failed for %s", user_id)


CurrentUserDep = Depends(get_current_user)
