from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse

from ..auth import CurrentUser, get_current_user
from ..config import Settings, get_settings
from ..deps import get_db, get_registry, rate_limiter
from ..ml.registry import ModelRegistry
from ..schemas import AssistantStatus, ChatMessage, ChatRequest, Conversation, ConversationCreate
from ..services.assistant import SYSTEM_PROMPT, ChatBackend, describe_analysis, describe_modules
from ..services.database import Database, Query, eq

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/assistant", tags=["assistant"])

HISTORY_LIMIT = 30


def get_backend(request: Request) -> ChatBackend:
    backend = getattr(request.app.state, "assistant", None)
    if backend is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The assistant is not configured. Set ANTHROPIC_API_KEY on the server.")
    return backend


async def owned_conversation(db: Database, user: CurrentUser, conversation_id: str) -> dict:
    try:
        uuid.UUID(conversation_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.") from exc
    rows, _ = await db.select(
        "assistant_conversations", Query(filters=[eq("id", conversation_id), eq("user_id", user.id)], limit=1, order_by=None)
    )
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    return rows[0]


@router.get("/status", response_model=AssistantStatus, response_model_by_alias=True)
async def assistant_status(request: Request, _: CurrentUser = Depends(get_current_user)) -> AssistantStatus:
    backend = getattr(request.app.state, "assistant", None)
    return AssistantStatus(enabled=backend is not None, model=getattr(backend, "model", None))


@router.get("/conversations", response_model=list[Conversation], response_model_by_alias=True)
async def list_conversations(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> list[Conversation]:
    rows, _ = await db.select(
        "assistant_conversations", Query(filters=[eq("user_id", user.id)], order_by="updated_at", limit=50)
    )
    return [Conversation.model_validate(r) for r in rows]


@router.post("/conversations", response_model=Conversation, response_model_by_alias=True, status_code=201)
async def create_conversation(
    body: ConversationCreate, user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)
) -> Conversation:
    if body.analysis_id:
        from .analyses import get_owned  # noqa: PLC0415

        await get_owned(db, user, body.analysis_id)
    now = datetime.now(timezone.utc).isoformat()
    row = await db.insert(
        "assistant_conversations",
        {"user_id": user.id, "title": (body.title or "New conversation").strip()[:120], "analysis_id": body.analysis_id, "updated_at": now},
    )
    return Conversation.model_validate(row)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: str, user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)
) -> Response:
    await owned_conversation(db, user, conversation_id)
    await db.delete("assistant_messages", [eq("conversation_id", conversation_id), eq("user_id", user.id)])
    await db.delete("assistant_conversations", [eq("id", conversation_id), eq("user_id", user.id)])
    return Response(status_code=204)


@router.get("/conversations/{conversation_id}/messages", response_model=list[ChatMessage], response_model_by_alias=True)
async def list_messages(
    conversation_id: str, user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)
) -> list[ChatMessage]:
    await owned_conversation(db, user, conversation_id)
    rows, _ = await db.select(
        "assistant_messages",
        Query(filters=[eq("conversation_id", conversation_id), eq("user_id", user.id)], descending=False, limit=500),
    )
    return [ChatMessage.model_validate(r) for r in rows]


def merge_turns(rows: list[dict]) -> list[dict]:
    """Messages API needs alternating turns starting with the user; merge any repeats left by failed replies."""
    merged: list[dict] = []
    for row in rows:
        if not merged and row["role"] != "user":
            continue
        if merged and merged[-1]["role"] == row["role"]:
            merged[-1]["content"] += "\n\n" + row["content"]
        else:
            merged.append({"role": row["role"], "content": row["content"]})
    return merged


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: str,
    body: ChatRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    registry: ModelRegistry = Depends(get_registry),
    backend: ChatBackend = Depends(get_backend),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    rate_limiter.check("assistant", user.id, settings.assistant_rate_per_minute)
    conversation = await owned_conversation(db, user, conversation_id)

    history, _ = await db.select(
        "assistant_messages",
        Query(filters=[eq("conversation_id", conversation_id), eq("user_id", user.id)], limit=HISTORY_LIMIT),
    )
    history.reverse()  # newest-first page -> chronological order
    user_row = await db.insert(
        "assistant_messages", {"conversation_id": conversation_id, "user_id": user.id, "role": "user", "content": body.content}
    )

    context = ""
    if conversation.get("analysis_id"):
        rows, _ = await db.select(
            "analyses", Query(filters=[eq("id", conversation["analysis_id"]), eq("user_id", user.id)], limit=1, order_by=None)
        )
        if rows:
            context = describe_analysis(rows[0], registry)
    system = SYSTEM_PROMPT.format(modules=describe_modules(registry), context=context)
    messages = merge_turns(history + [{"role": "user", "content": body.content}])

    is_first = not history and conversation.get("title") in (None, "", "New conversation")

    async def events():
        yield _sse({"type": "start", "userMessageId": user_row["id"]})
        chunks: list[str] = []
        try:
            async for text in backend.stream(system, messages):
                chunks.append(text)
                yield _sse({"type": "delta", "text": text})
        except Exception:
            log.exception("Assistant stream failed")
            yield _sse({"type": "error", "message": "The assistant could not complete this reply. Try again."})
        reply = "".join(chunks).strip()
        if reply:
            saved = await db.insert(
                "assistant_messages", {"conversation_id": conversation_id, "user_id": user.id, "role": "assistant", "content": reply}
            )
            changes: dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
            if is_first:
                title = " ".join(body.content.split())
                changes["title"] = title[:60] + ("…" if len(title) > 60 else "")
            await db.update("assistant_conversations", [eq("id", conversation_id), eq("user_id", user.id)], changes)
            yield _sse({"type": "done", "messageId": saved["id"], "title": changes.get("title")})

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
