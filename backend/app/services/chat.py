
from datetime import datetime, timezone

from fastapi import HTTPException, status
from redis.asyncio import Redis
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.services.moderation import moderate_chat_message
from app.services.websocket_manager import manager


async def send_chat_message(
    db: Session,
    redis: Redis,
    match_id: str,
    user: User,
    message_text: str,
) -> ChatMessage:
    # Verify that the match exists.
    match = db.get(Match, match_id)

    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    # Rate limit: 5 messages per user in 10 seconds.
    rate_limit_key = f"chat:rate:{user.id}"

    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.incr(rate_limit_key)
            pipe.expire(rate_limit_key, 10)
            results = await pipe.execute()

        message_count = int(results[0])

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat service is temporarily unavailable.",
        ) from exc

    if message_count > 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You can send only 5 messages every 10 seconds.",
        )

    # Moderate the message using Gemini.
    try:
        is_approved = await __import__("asyncio").to_thread(
            moderate_chat_message,
            message_text,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message moderation is temporarily unavailable.",
        ) from exc

    if not is_approved:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Your message was blocked by chat moderation.",
        )

    # Save the approved message.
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

    # Broadcast the saved message to connected fans.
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
        # The message is already saved. Do not report it as unsaved.
        # The database remains the source of truth.
        pass

    return chat_message
