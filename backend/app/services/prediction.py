
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.innings import Innings
from app.models.ball import Ball
from app.models.prediction import Prediction
from app.models.prediction_score import PredictionScore


BUCKET_ORDER = {
    "0-5": 0,
    "6-10": 1,
    "11+": 2,
}

DEMO_OVERS_LIMIT = 20


def get_prediction_points(
    predicted_bucket: str,
    actual_bucket: str,
) -> int:
    """Calculate points for a prediction."""

    if predicted_bucket == actual_bucket:
        return 10

    predicted_index = BUCKET_ORDER[predicted_bucket]
    actual_index = BUCKET_ORDER[actual_bucket]

    if abs(predicted_index - actual_index) == 1:
        return 3

    return 0


def get_runs_bucket(total_runs: int) -> str:
    """Convert over runs into a prediction bucket."""

    if total_runs <= 5:
        return "0-5"

    if total_runs <= 10:
        return "6-10"

    return "11+"


def submit_prediction(
    db: Session,
    match_id: str,
    user_id: int,
    innings_number: int,
    over_number: int,
    bucket: str,
) -> Prediction:
    """
    Validate and save a user's prediction for the next
    available upcoming over.

    The match row is locked to prevent a race between
    prediction submission and ball recording.
    """

    # Lock the match to serialize prediction submission
    # against ball recording.
    match = (
        db.query(Match)
        .filter(Match.id == match_id)
        .with_for_update()
        .first()
    )

    if match is None:
        raise ValueError("Match not found.")

    # Lock the requested innings.
    innings = (
        db.query(Innings)
        .filter(
            Innings.match_id == match_id,
            Innings.innings_number == innings_number,
        )
        .with_for_update()
        .first()
    )

    if innings is None:
        raise ValueError("Innings not found.")

    if innings.status != "in_progress":
        raise ValueError("This innings is not in progress.")

    if match.current_innings_id != innings.id:
        raise ValueError("This is not the current innings.")

    # Reject predictions after the innings reaches its limit.
    if innings.legal_balls >= DEMO_OVERS_LIMIT * 6:
        raise ValueError("The innings has reached its over limit.")

    # Calculate the over based on legal deliveries only.
    current_over = innings.legal_balls // 6 + 1

    # Determine whether the current over has started.
    current_over_started = (
        db.query(Ball.id)
        .filter(
            Ball.match_id == match_id,
            Ball.innings_id == innings.id,
            Ball.over_number == current_over,
        )
        .first()
        is not None
    )

    # If the current over has started, predictions are
    # accepted for the next over.
    #
    # If the current over has not started, predictions
    # are accepted for the current over.
    expected_over = (
        current_over + 1
        if current_over_started
        else current_over
    )

    if over_number != expected_over:
        raise ValueError(
            f"Predictions are allowed only for the next "
            f"upcoming over: {expected_over}."
        )

    # Ensure the requested over has not already started.
    first_delivery = (
        db.query(Ball.id)
        .filter(
            Ball.match_id == match_id,
            Ball.innings_id == innings.id,
            Ball.over_number == over_number,
        )
        .first()
    )

    if first_delivery is not None:
        raise ValueError(
            "Predictions are locked because this over has started."
        )

    # One prediction per user, match, innings and over.
    existing_prediction = (
        db.query(Prediction)
        .filter(
            Prediction.user_id == user_id,
            Prediction.match_id == match_id,
            Prediction.innings_number == innings_number,
            Prediction.over_number == over_number,
        )
        .first()
    )

    if existing_prediction is not None:
        raise ValueError(
            "You have already predicted for this over."
        )

    prediction = Prediction(
        user_id=user_id,
        match_id=match_id,
        innings_number=innings_number,
        over_number=over_number,
        bucket=bucket,
    )

    db.add(prediction)
    db.flush()

    return prediction


def score_completed_over(
    db: Session,
    match_id: str,
    innings_id: int,
    innings_number: int,
    over_number: int,
    allow_partial: bool = False,
) -> int:
    """
    Score predictions for a completed over.

    Normal over:
        Requires six legal deliveries.

    Final innings over:
        Can be scored with fewer than six legal deliveries
        when the innings has ended.
    """

    balls = (
        db.query(Ball)
        .filter(
            Ball.match_id == match_id,
            Ball.innings_id == innings_id,
            Ball.over_number == over_number,
        )
        .order_by(Ball.seq.asc())
        .all()
    )

    legal_balls = sum(
        1 for ball in balls if ball.is_legal
    )

    if legal_balls == 0:
        return 0

    if legal_balls < 6 and not allow_partial:
        return 0

    actual_runs = sum(
        ball.total_runs for ball in balls
    )

    actual_bucket = get_runs_bucket(actual_runs)

    # Only score predictions that have not already been settled.
    predictions = (
        db.query(Prediction)
        .filter(
            Prediction.match_id == match_id,
            Prediction.innings_number == innings_number,
            Prediction.over_number == over_number,
            Prediction.scored_at.is_(None),
        )
        .with_for_update()
        .all()
    )

    scored_count = 0

    for prediction in predictions:

        score = (
            db.query(PredictionScore)
            .filter(
                PredictionScore.user_id == prediction.user_id,
                PredictionScore.match_id == match_id,
            )
            .with_for_update()
            .first()
        )

        if score is None:
            score = PredictionScore(
                user_id=prediction.user_id,
                match_id=match_id,
                points=0,
                correct_predictions=0,
                total_predictions=0,
            )

            db.add(score)
            db.flush()

        points = get_prediction_points(
            prediction.bucket,
            actual_bucket,
        )

        score.points += points
        score.total_predictions += 1

        if prediction.bucket == actual_bucket:
            score.correct_predictions += 1

        prediction.scored_at = datetime.now(timezone.utc)

        scored_count += 1

    return scored_count
