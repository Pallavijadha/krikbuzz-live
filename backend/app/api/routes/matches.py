from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, exists, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.schemas.match import InningsResponse, MatchResponse
from app.services.prediction import DEMO_OVERS_LIMIT

router = APIRouter()


def format_overs(legal_balls: int) -> str:
    """Convert legal deliveries into cricket overs notation."""
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    """Calculate run rate using legal deliveries."""
    if legal_balls == 0:
        return 0.0

    return round(total_runs / (legal_balls / 6), 2)


def build_innings_response(
    innings: Innings,
    current_over_started: bool,
) -> InningsResponse:
    prediction_target_over = None

    if (
        innings.status == "in_progress"
        and innings.legal_balls < DEMO_OVERS_LIMIT * 6
    ):
        current_over = innings.legal_balls // 6 + 1
        target_over = current_over + int(current_over_started)

        if target_over <= DEMO_OVERS_LIMIT:
            prediction_target_over = target_over

    return InningsResponse(
        id=innings.id,
        innings_number=innings.innings_number,
        batting_team=innings.batting_team,
        bowling_team=innings.bowling_team,
        total_runs=innings.total_runs,
        total_wickets=innings.total_wickets,
        legal_balls=innings.legal_balls,
        overs=format_overs(innings.legal_balls),
        run_rate=calculate_run_rate(
            innings.total_runs,
            innings.legal_balls,
        ),
        status=innings.status,
        prediction_target_over=prediction_target_over,
    )


def build_match_response(
    match: Match,
    innings: Innings | None,
    current_over_started: bool,
) -> MatchResponse:
    current_innings = (
        build_innings_response(innings, current_over_started)
        if innings
        else None
    )

    return MatchResponse(
        id=match.id,
        team_a=match.team_a,
        team_b=match.team_b,
        team_a_short=match.team_a_short,
        team_b_short=match.team_b_short,
        venue=match.venue,
        status=match.status,
        total_runs=match.total_runs,
        total_wickets=match.total_wickets,
        legal_balls=match.legal_balls,
        overs=format_overs(match.legal_balls),
        run_rate=calculate_run_rate(
            match.total_runs,
            match.legal_balls,
        ),
        current_innings=current_innings,
    )


def match_state_query():
    current_over_started = exists().where(
        Ball.match_id == Match.id,
        Ball.innings_id == Innings.id,
        Ball.over_number == (Innings.legal_balls // 6 + 1),
    )

    return (
        select(
            Match,
            Innings,
            current_over_started.label("current_over_started"),
        )
        .outerjoin(
            Innings,
            and_(
                Innings.id == Match.current_innings_id,
                Innings.match_id == Match.id,
            ),
        )
    )


@router.get(
    "",
    response_model=list[MatchResponse],
    status_code=status.HTTP_200_OK,
)
def get_matches(db: Session = Depends(get_db)):
    """Return all available matches."""

    rows = db.execute(
        match_state_query().order_by(Match.created_at.desc())
    ).all()

    return [
        build_match_response(match, innings, current_over_started)
        for match, innings, current_over_started in rows
    ]


@router.get(
    "/{match_id}",
    response_model=MatchResponse,
    status_code=status.HTTP_200_OK,
)
def get_match(
    match_id: str,
    db: Session = Depends(get_db),
):
    """Return details of one match."""

    row = db.execute(
        match_state_query().where(Match.id == match_id)
    ).first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    match, innings, current_over_started = row

    return build_match_response(match, innings, current_over_started)