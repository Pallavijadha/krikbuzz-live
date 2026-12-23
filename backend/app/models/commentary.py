
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Commentary(Base):
    __tablename__ = "commentary"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    ball_id: Mapped[int] = mapped_column(
        ForeignKey("balls.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    match_id: Mapped[str] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    commentary_text: Mapped[str] = mapped_column(Text, nullable=False)

    ai_provider: Mapped[str] = mapped_column(
        String(50), default="gemini", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
