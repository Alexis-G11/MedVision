from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user
from ..deps import get_db
from ..schemas import DailyCount, Dashboard
from ..services.database import Database, Query, eq
from .analyses import SUMMARY_COLUMNS, to_summary

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

WINDOW_DAYS = 14


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@router.get("", response_model=Dashboard, response_model_by_alias=True)
async def dashboard(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> Dashboard:
    rows, total = await db.select(
        "analyses", Query(filters=[eq("user_id", user.id)], limit=5000, columns=SUMMARY_COLUMNS)
    )
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=WINDOW_DAYS - 1)
    daily = Counter()
    week = 0
    for r in rows:
        day = _parse(r["created_at"]).date()
        if day >= start:
            daily[day] += 1
        if day > today - timedelta(days=7):
            week += 1
    confidences = [r["confidence"] for r in rows if r.get("confidence") is not None]
    return Dashboard(
        total_analyses=total,
        analyses_this_week=week,
        by_module=dict(Counter(r["module"] for r in rows)),
        by_label=dict(Counter(r["predicted_label"] for r in rows if r.get("predicted_label"))),
        by_review_status=dict(Counter(r.get("review_status") or "unreviewed" for r in rows)),
        by_output_status=dict(Counter(r.get("output_status") or "result_available" for r in rows)),
        daily=[DailyCount(date=(start + timedelta(days=i)).isoformat(), count=daily[start + timedelta(days=i)]) for i in range(WINDOW_DAYS)],
        mean_confidence=sum(confidences) / len(confidences) if confidences else None,
        recent=[to_summary(r) for r in rows[:6]],
    )
