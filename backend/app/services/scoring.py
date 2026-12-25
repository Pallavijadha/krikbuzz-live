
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
    Complete the current innings and start the next innings.

    The demo match remains live continuously.
    Innings numbers increase sequentially to preserve
    the existing unique constraint on match_id and innings_number.
    """

    if match.id != innings.match_id:
        raise ValueError("Innings does not belong to this match.")

    if innings.status != "in_progress":
        return None

    # Check whether innings has actually finished.
    if (
        innings.total_wickets < MAX_WICKETS
        and innings.legal_balls < DEMO_OVERS_LIMIT * 6
    ):
        return None

    # Settle predictions for the final incomplete over.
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

    # Complete the current innings.
    innings.status = "completed"
    db.flush()

    # Alternate batting and bowling teams.
    next_batting_team = (
        match.team_b
        if innings.batting_team == match.team_a
        else match.team_a
    )

    next_bowling_team = (
        match.team_a
        if next_batting_team == match.team_b
        else match.team_b
    )

    # Create the next innings with an increasing number.
    next_innings = Innings(
        match_id=match.id,
        innings_number=innings.innings_number + 1,
        batting_team=next_batting_team,
        bowling_team=next_bowling_team,
        total_runs=0,
        total_wickets=0,
        legal_balls=0,
        status="in_progress",
    )

    db.add(next_innings)
    db.flush()

    # Point the match to its new current innings.
    match.current_innings_id = next_innings.id
    match.status = "live"

    # Reset current innings scoreboard totals.
    match.total_runs = 0
    match.total_wickets = 0
    match.legal_balls = 0
    match.current_over = 0

    return next_innings
