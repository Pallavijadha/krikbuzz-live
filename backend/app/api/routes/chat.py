
from fastapi import APIRouter, Depends, Query, status
from redis.asyncio import Redis
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.chat_message import ChatMessage
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse
from app.services.chat import send_chat_message

router = APIRouter()


async def get_redis() -> Redis:
    from app.services.websocket_manager import manager

    if manager.redis is None:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat service is temporarily unavailable.",
        )

    return manager.redis


@router.post(
    "/{match_id}/chat",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_message(
    match_id: str,
    payload: ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
):
    return await send_chat_message(
        db=db,
        redis=redis,
        match_id=match_id,
        user=current_user,
        message_text=payload.text.strip(),
    )


@router.get(
    "/{match_id}/chat",
    response_model=list[ChatMessageResponse],
)
def get_chat_history(
    match_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    before_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ChatMessage).filter(
        ChatMessage.match_id == match_id,
        ChatMessage.moderation_status == "approved",
    )

    if before_id is not None:
        query = query.filter(ChatMessage.id < before_id)

    messages = (
        query.order_by(desc(ChatMessage.id))
        .limit(limit)
        .all()
    )

    return list(reversed(messages))
