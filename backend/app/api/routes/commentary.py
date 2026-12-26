from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.ball import Ball
from app.models.commentary import Commentary
from app.models.innings import Innings
from app.models.match import Match
from app.models.user import User

router = APIRouter()


@router.get(
    "/{match_id}/commentary",
    status_code=status.HTTP_200_OK,
)
def get_commentary_history(
    match_id: str,
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return saved AI commentary in ball sequence order.
    Requires an authenticated fan account.
    """

    match_exists = (
        db.query(Match.id)
        .filter(Match.id == match_id)
        .first()
    )

    if match_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    rows = (
        db.query(Commentary, Ball, Innings)
        .join(Ball, Commentary.ball_id == Ball.id)
        .join(Innings, Ball.innings_id == Innings.id)
        .filter(Commentary.match_id == match_id)
        .order_by(Ball.seq.desc())
        .limit(limit)
        .all()
    )

    rows.reverse()

    return [
        {
            "id": commentary.id,
            "match_id": commentary.match_id,
            "ball_id": commentary.ball_id,
            "seq": ball.seq,
            "innings_number": innings.innings_number,
            "over_number": ball.over_number,
            "ball_number": ball.ball_number,
            "commentary_text": commentary.commentary_text,
            "ai_provider": commentary.ai_provider,
            "created_at": commentary.created_at,
        }
        for commentary, ball, innings in rows
    ]
