
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.match import Match
from app.models.innings import Innings
from app.schemas.match import MatchResponse, InningsResponse

router = APIRouter()


def format_overs(legal_balls: int) -> str:
    """Convert legal deliveries into cricket overs notation."""
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    """Calculate run rate using legal deliveries."""
    if legal_balls == 0:
        return 0.0

    return round(total_runs / (legal_balls / 6), 2)


def build_innings_response(innings: Innings) -> InningsResponse:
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
    )


def build_match_response(
    match: Match,
    db: Session,
) -> MatchResponse:

    current_innings = None

    if match.current_innings_id is not None:
        innings = db.query(Innings).filter(
            Innings.id == match.current_innings_id,
            Innings.match_id == match.id,
        ).first()

        if innings:
            current_innings = build_innings_response(innings)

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


@router.get(
    "",
    response_model=list[MatchResponse],
    status_code=status.HTTP_200_OK,
)
def get_matches(db: Session = Depends(get_db)):
    """Return all available matches."""

    matches = db.query(Match).order_by(
        Match.created_at.desc()
    ).all()

    return [
        build_match_response(match, db)
        for match in matches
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

    match = db.query(Match).filter(
        Match.id == match_id
    ).first()

    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    return build_match_response(match, db)
