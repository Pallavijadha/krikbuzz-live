
import asyncio
from datetime import datetime, timezone

from fastapi import HTTPException, status
from redis.asyncio import Redis
from sqlalchemy.orm import Session

from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.services.moderation import (
    ModerationRateLimitError,
    moderate_chat_message,
)
from app.services.websocket_manager import manager


# Maximum 5 messages per user in each fixed 10-second window.
CHAT_RATE_LIMIT = 5
CHAT_RATE_WINDOW_SECONDS = 10

# Atomic Redis script:
# 1. Increment the user's message counter.
# 2. Set expiry only when the counter is created.
# This prevents concurrent requests from resetting the window.
RATE_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])

if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end

return count
"""


async def send_chat_message(
    db: Session,
    redis: Redis,
    match_id: str,
    user: User,
    message_text: str,
) -> ChatMessage:

    # --------------------------------------------------
    # 1. Verify that the match exists.
    # --------------------------------------------------
    match = db.get(Match, match_id)

    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    # --------------------------------------------------
    # 2. Rate limit: 5 messages per user per 10 seconds.
    # --------------------------------------------------
    rate_limit_key = f"chat:rate:{user.id}"

    try:
        message_count = int(
            await redis.eval(
                RATE_LIMIT_SCRIPT,
                1,
                rate_limit_key,
                CHAT_RATE_WINDOW_SECONDS,
            )
        )

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat service is temporarily unavailable.",
        ) from exc

    if message_count > CHAT_RATE_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You can send only 5 messages every 10 seconds.",
            headers={"Retry-After": str(CHAT_RATE_WINDOW_SECONDS)},
        )

    # --------------------------------------------------
    # 3. AI moderation using Groq.
    # --------------------------------------------------
    try:
        is_approved = await asyncio.to_thread(
            moderate_chat_message,
            message_text,
        )

    except ModerationRateLimitError as exc:
        headers = (
            {"Retry-After": str(exc.retry_after)}
            if exc.retry_after
            else None
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Chat moderation has reached its AI request limit. "
                "Please try again later."
            ),
            headers=headers,
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message moderation is temporarily unavailable.",
        ) from exc

    # Reject messages that violate moderation policy.
    if not is_approved:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Your message was blocked by chat moderation.",
        )

    # --------------------------------------------------
    # 4. Save approved message in PostgreSQL.
    # --------------------------------------------------
    chat_message = ChatMessage(
        user_id=user.id,
        match_id=match_id,
        text=message_text,
        moderation_status="approved",
        created_at=datetime.now(timezone.utc),
    )

    try:
        db.add(chat_message)
        db.commit()
        db.refresh(chat_message)

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save chat message.",
        ) from exc

    # --------------------------------------------------
    # 5. Broadcast message to connected fans using Redis.
    # --------------------------------------------------
    try:
        await manager.broadcast(
            match_id,
            {
                "type": "chat",
                "id": chat_message.id,
                "user_id": chat_message.user_id,
                "user_name": user.name,
                "match_id": chat_message.match_id,
                "text": chat_message.text,
                "created_at": chat_message.created_at.isoformat(),
            },
        )

    except Exception:
        # Message is already persisted.
        # Database remains the source of truth.
        pass

    return chat_message
