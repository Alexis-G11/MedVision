from __future__ import annotations

from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user
from ..deps import get_db
from ..schemas import Profile, ProfileUpdate
from ..services.database import Database, Query, eq

router = APIRouter(prefix="/api/me", tags=["profile"])


async def load_profile(db: Database, user: CurrentUser) -> dict:
    rows, _ = await db.select("profiles", Query(filters=[eq("id", user.id)], limit=1, order_by=None))
    if rows:
        return rows[0]
    # The signup trigger normally creates the row; this covers users created before the migration.
    return await db.upsert("profiles", {"id": user.id, "full_name": user.full_name, "preferences": {}}, on_conflict="id")


@router.get("", response_model=Profile, response_model_by_alias=True)
async def get_me(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> Profile:
    row = await load_profile(db, user)
    return Profile.model_validate({**row, "email": user.email})


@router.patch("", response_model=Profile, response_model_by_alias=True)
async def update_me(
    body: ProfileUpdate, user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)
) -> Profile:
    current = await load_profile(db, user)
    changes = body.model_dump(exclude_none=True, by_alias=False)
    if "preferences" in changes:
        changes["preferences"] = {**(current.get("preferences") or {}), **changes["preferences"]}
    for key in ("full_name", "role", "institution"):
        if key in changes:
            changes[key] = changes[key].strip() or None
    if changes:
        rows = await db.update("profiles", [eq("id", user.id)], changes)
        current = rows[0] if rows else {**current, **changes}
    return Profile.model_validate({**current, "email": user.email})
