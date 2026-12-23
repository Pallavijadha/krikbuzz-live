
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Ball(Base):
    __tablename__ = "balls"

    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_ball_match_seq"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    match_id: Mapped[str] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    innings_id: Mapped[int] = mapped_column(
        ForeignKey("innings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    seq: Mapped[int] = mapped_column(Integer, nullable=False)

    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_number: Mapped[int] = mapped_column(Integer, nullable=False)

    striker: Mapped[str | None] = mapped_column(String(100), nullable=True)
    non_striker: Mapped[str | None] = mapped_column(String(100), nullable=True)
    bowler: Mapped[str | None] = mapped_column(String(100), nullable=True)

    batter_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extra_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    extra_type: Mapped[str | None] = mapped_column(String(20), nullable=True)

    is_legal: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    is_wicket: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    wicket_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    dismissed_player: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
