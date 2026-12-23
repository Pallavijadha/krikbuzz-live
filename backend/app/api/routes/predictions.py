
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.match import Match
from app.db.session import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.prediction import (
    PredictionCreate,
    PredictionResponse,
)
from app.services.prediction import submit_prediction
from app.schemas.leaderboard import LeaderboardEntry
from sqlalchemy import desc
from app.models.prediction_score import PredictionScore

router = APIRouter()


@router.post(
    "/{match_id}/predictions",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_prediction(
    match_id: str,
    data: PredictionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Submit one prediction for an upcoming over.

    The user ID is obtained from the authenticated JWT.
    """

    try:
        prediction = submit_prediction(
            db=db,
            match_id=match_id,
            user_id=current_user.id,
            innings_number=data.innings,
            over_number=data.over,
            bucket=data.bucket,
        )

        db.commit()
        db.refresh(prediction)

        return prediction

    except ValueError as exc:
        db.rollback()

        message = str(exc)

        if message in ("Match not found.", "Innings not found."):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already predicted for this over.",
        )

    except Exception:
        db.rollback()
        raise


@router.get(
    "/{match_id}/leaderboard",
    response_model=list[LeaderboardEntry],
)
def get_leaderboard(
    match_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    match = db.query(Match).filter(
        Match.id == match_id
    ).first()

    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    results = (
        db.query(
            PredictionScore,
            User.name,
        )
        .join(User, User.id == PredictionScore.user_id)
        .filter(PredictionScore.match_id == match_id)
        .order_by(
            desc(PredictionScore.points),
            desc(PredictionScore.correct_predictions),
            desc(PredictionScore.total_predictions),
            PredictionScore.user_id.asc(),
        )
        .all()
    )

    leaderboard = []

    for position, (score, name) in enumerate(results, start=1):
        leaderboard.append(
            LeaderboardEntry(
                rank=position,
                user_id=score.user_id,
                name=name,
                points=score.points,
                correct_predictions=score.correct_predictions,
                total_predictions=score.total_predictions,
            )
        )

    return leaderboard