
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.match import Match
from app.models.innings import Innings
from app.models.ball import Ball
from app.schemas.ball import (
    BallCreate,
    BallResponse,
    BallListResponse,
)
from app.services.scoring import record_ball
from app.services.websocket_manager import manager


router = APIRouter()


async def broadcast_ball_event(event: dict):
    """
    Publish a committed ball event through Redis Pub/Sub.
    """
    await manager.broadcast(
        event["match_id"],
        event,
    )


@router.post(
    "/{match_id}/balls",
    response_model=BallResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ball(
    match_id: str,
    data: BallCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Create a ball delivery and broadcast it to connected fans.
    """

    match = (
        db.query(Match)
        .filter(Match.id == match_id)
        .with_for_update()
        .first()
    )

    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    innings = (
        db.query(Innings)
        .filter(
            Innings.id == match.current_innings_id,
            Innings.match_id == match.id,
        )
        .with_for_update()
        .first()
    )

    if innings is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Current innings not found.",
        )

    try:
        ball = record_ball(
            db,
            match,
            innings,
            data,
        )

        # Commit the delivery before broadcasting.
        db.commit()
        db.refresh(ball)
        db.refresh(innings)

        # Prepare the WebSocket event.
        event = {
            "type": "ball",
            "event": "ball",
            "match_id": ball.match_id,
            "seq": ball.seq,
            "innings_id": ball.innings_id,
            "innings_number": innings.innings_number,
            "over_number": ball.over_number,
            "ball_number": ball.ball_number,
            "striker": ball.striker,
            "non_striker": ball.non_striker,
            "bowler": ball.bowler,
            "batter_runs": ball.batter_runs,
            "extra_runs": ball.extra_runs,
            "total_runs": ball.total_runs,
            "extra_type": ball.extra_type,
            "is_legal": ball.is_legal,
            "is_wicket": ball.is_wicket,
            "wicket_type": ball.wicket_type,
            "dismissed_player": ball.dismissed_player,
            "innings_score": innings.total_runs,
            "innings_wickets": innings.total_wickets,
            "innings_legal_balls": innings.legal_balls,
            "next_innings_id": None,
        }

        # Publish after the API response is prepared.
        background_tasks.add_task(
            broadcast_ball_event,
            event,
        )

        return ball

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except Exception:
        db.rollback()
        raise


@router.get(
    "/{match_id}/balls",
    response_model=BallListResponse,
    status_code=status.HTTP_200_OK,
)
def get_balls(
    match_id: str,
    since: int = Query(
        default=0,
        ge=0,
    ),
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),
    db: Session = Depends(get_db),
):
    """
    Return deliveries after the supplied sequence number.
    """

    match = (
        db.query(Match)
        .filter(Match.id == match_id)
        .first()
    )

    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    balls = (
        db.query(Ball)
        .filter(
            Ball.match_id == match_id,
            Ball.seq > since,
        )
        .order_by(Ball.seq.asc())
        .limit(limit)
        .all()
    )

    return {
        "balls": balls,
    }
