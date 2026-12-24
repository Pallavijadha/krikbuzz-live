
from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.innings import Innings
from app.models.ball import Ball
from app.schemas.ball import BallCreate
from app.services.prediction import score_completed_over


DEMO_OVERS_LIMIT = 20
MAX_WICKETS = 10


def calculate_delivery(data: BallCreate) -> dict:
    total_runs = data.batter_runs + data.extra_runs
    is_legal = data.extra_type not in ("wide", "no_ball")

    return {
        "total_runs": total_runs,
        "is_legal": is_legal,
        "is_wicket": data.is_wicket,
    }


def record_ball(
    db: Session,
    match: Match,
    innings: Innings,
    data: BallCreate,
) -> Ball:

    if match.id != innings.match_id:
        raise ValueError("Innings does not belong to this match.")

    if innings.status != "in_progress":
        raise ValueError("This innings is not in progress.")

    if match.current_innings_id != innings.id:
        raise ValueError("This is not the current innings.")

    if innings.total_wickets >= MAX_WICKETS:
        raise ValueError("All wickets have already fallen.")

    if innings.legal_balls >= DEMO_OVERS_LIMIT * 6:
        raise ValueError("Innings overs limit has been reached.")

    calculated = calculate_delivery(data)

    next_seq = match.last_ball_seq + 1
    legal_balls_before = innings.legal_balls

    current_over_number = legal_balls_before // 6 + 1

    ball = Ball(
        match_id=match.id,
        innings_id=innings.id,
        seq=next_seq,
        over_number=current_over_number,
        ball_number=legal_balls_before % 6 + 1,
        striker=data.striker,
        non_striker=data.non_striker,
        bowler=data.bowler,
        batter_runs=data.batter_runs,
        extra_runs=data.extra_runs,
        total_runs=calculated["total_runs"],
        extra_type=data.extra_type,
        is_legal=calculated["is_legal"],
        is_wicket=data.is_wicket,
        wicket_type=data.wicket_type,
        dismissed_player=data.dismissed_player,
    )

    db.add(ball)

    db.flush()

    innings.total_runs += calculated["total_runs"]
    match.total_runs += calculated["total_runs"]

    if calculated["is_legal"]:
        innings.legal_balls += 1
        match.legal_balls += 1

    if calculated["is_wicket"]:
        innings.total_wickets += 1
        match.total_wickets += 1

    match.last_ball_seq = next_seq
    match.current_over = innings.legal_balls // 6

    # Score predictions after the sixth legal delivery.
    # The scoring happens in the same database transaction
    # as the ball recording.
    if (
        calculated["is_legal"]
        and innings.legal_balls % 6 == 0
    ):
        score_completed_over(
            db=db,
            match_id=match.id,
            innings_id=innings.id,
            innings_number=innings.innings_number,
            over_number=current_over_number,
        )

    return ball


def complete_innings(
    db: Session,
    match: Match,
    innings: Innings,
) -> Innings | None:
    """
    Complete an innings.
    Start the second innings after the first.
    Mark the match completed after the second innings.
    """

    if match.id != innings.match_id:
        raise ValueError("Innings does not belong to this match.")

    if innings.status != "in_progress":
        return None

    if (
        innings.total_wickets < MAX_WICKETS
        and innings.legal_balls < DEMO_OVERS_LIMIT * 6
    ):
        return None

    # Settle predictions for the final partial over.
    remaining_legal_balls = innings.legal_balls % 6

    if remaining_legal_balls > 0:
        final_over_number = innings.legal_balls // 6 + 1

        score_completed_over(
            db=db,
            match_id=match.id,
            innings_id=innings.id,
            innings_number=innings.innings_number,
            over_number=final_over_number,
            allow_partial=True,
        )

    innings.status = "completed"
    db.flush()

    # A normal demo match has only two innings.
    if innings.innings_number >= 2:
        match.status = "completed"
        match.current_innings_id = None

        return None

    # Start the second innings.
    next_innings = Innings(
        match_id=match.id,
        innings_number=2,
        batting_team=match.team_b,
        bowling_team=match.team_a,
        total_runs=0,
        total_wickets=0,
        legal_balls=0,
        status="in_progress",
    )

    db.add(next_innings)
    db.flush()

    match.current_innings_id = next_innings.id

    # Reset current innings scoreboard fields.
    match.total_runs = 0
    match.total_wickets = 0
    match.legal_balls = 0
    match.current_over = 0

    return next_innings
