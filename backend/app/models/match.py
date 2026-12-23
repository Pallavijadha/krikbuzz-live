
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
    )

    team_a: Mapped[str] = mapped_column(String(100), nullable=False)
    team_b: Mapped[str] = mapped_column(String(100), nullable=False)

    team_a_short: Mapped[str] = mapped_column(String(10), nullable=False)
    team_b_short: Mapped[str] = mapped_column(String(10), nullable=False)

    venue: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="live",
        nullable=False,
    )

    # References the active innings ID at application level.
    # Intentionally no foreign key to avoid circular table dependencies.
    current_innings_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    legal_balls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_over: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_ball_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
