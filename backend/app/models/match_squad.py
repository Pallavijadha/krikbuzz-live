
from sqlalchemy import Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class MatchSquad(Base):
    __tablename__ = "match_squads"

    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "player_id",
            name="uq_match_squad_player",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    match_id: Mapped[str] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    is_playing: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    is_captain: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    is_wicketkeeper: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
