from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response, status

from ..auth import CurrentUser, get_current_user
from ..deps import get_db
from ..schemas import MarkRead, Notification, NotificationList
from ..services.database import Database, Filter, Query, eq

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=NotificationList, response_model_by_alias=True)
async def list_notifications(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> NotificationList:
    rows, _ = await db.select("notifications", Query(filters=[eq("user_id", user.id)], limit=30))
    _, unread = await db.select(
        "notifications", Query(filters=[eq("user_id", user.id), Filter("read_at", "is", None)], limit=1, columns="id", order_by=None)
    )
    return NotificationList(items=[Notification.model_validate(r) for r in rows], unread=unread)


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(body: MarkRead, user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> Response:
    filters = [eq("user_id", user.id), Filter("read_at", "is", None)]
    if body.ids:
        filters.append(Filter("id", "in", body.ids[:100]))
    await db.update("notifications", filters, {"read_at": datetime.now(timezone.utc).isoformat()})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
