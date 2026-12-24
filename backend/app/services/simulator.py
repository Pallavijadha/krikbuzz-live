
import asyncio
import logging
import random

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings
from app.models.ball import Ball
from app.models.team import Team
from app.models.player import Player
from app.models.match_squad import MatchSquad
from app.schemas.ball import BallCreate
from app.services.scoring import (
    record_ball,
    complete_innings,
    MAX_WICKETS,
    DEMO_OVERS_LIMIT,
)
from app.services.websocket_manager import manager


logger = logging.getLogger(__name__)

SIMULATOR_INTERVAL = 3

DELIVERY_OUTCOMES = [
    (0, 0, None, False),
    (1, 0, None, False),
    (2, 0, None, False),
    (3, 0, None, False),
    (4, 0, None, False),
    (6, 0, None, False),
    (0, 1, "wide", False),
    (0, 1, "no_ball", False),
    (0, 0, None, True),
]


def get_playing_players(db, match_id, team_name):
    """Load active playing XI members belonging to a team."""

    team = db.execute(
        select(Team).where(Team.name == team_name)
    ).scalar_one_or_none()

    if team is None:
        raise ValueError(f"Team not found: {team_name}")

    players = db.execute(
        select(Player)
        .join(MatchSquad, MatchSquad.player_id == Player.id)
        .where(
            MatchSquad.match_id == match_id,
            MatchSquad.is_playing.is_(True),
            Player.team_id == team.id,
            Player.is_active.is_(True),
        )
        .order_by(Player.id)
    ).scalars().all()

    return players


def generate_delivery(db, match, innings) -> BallCreate:
    """Generate a delivery using players from the database squads."""

    batting_players = get_playing_players(
        db,
        match.id,
        innings.batting_team,
    )

    bowling_players = get_playing_players(
        db,
        match.id,
        innings.bowling_team,
    )

    # Find players already dismissed in this innings.
    dismissed_names = set(
        db.execute(
            select(Ball.dismissed_player).where(
                Ball.innings_id == innings.id,
                Ball.is_wicket.is_(True),
                Ball.dismissed_player.is_not(None),
            )
        ).scalars().all()
    )

    eligible_batters = [
        player
        for player in batting_players
        if player.name not in dismissed_names
        and player.role in ("batter", "wicketkeeper", "all_rounder")
    ]

    eligible_bowlers = [
        player
        for player in bowling_players
        if player.role in ("bowler", "all_rounder")
    ]

    if len(eligible_batters) < 2:
        raise ValueError(
            f"Not enough eligible batters for {innings.batting_team}."
        )

    if not eligible_bowlers:
        raise ValueError(
            f"No eligible bowlers found for {innings.bowling_team}."
        )

    striker, non_striker = random.sample(eligible_batters, 2)
    bowler = random.choice(eligible_bowlers)

    batter_runs, extra_runs, extra_type, is_wicket = random.choice(
        DELIVERY_OUTCOMES
    )

    return BallCreate(
        striker=striker.name,
        non_striker=non_striker.name,
        bowler=bowler.name,
        batter_runs=batter_runs,
        extra_runs=extra_runs,
        extra_type=extra_type,
        is_wicket=is_wicket,
        wicket_type="bowled" if is_wicket else None,
        dismissed_player=striker.name if is_wicket else None,
    )


def simulate_one_delivery(match_id: str) -> dict | None:
    """Simulate and persist one delivery for the specified match."""

    with SessionLocal() as db:
        try:
            match = db.execute(
                select(Match)
                .where(Match.id == match_id)
                .with_for_update()
            ).scalar_one_or_none()

            if match is None:
                logger.error(
                    "Simulator match %s not found.",
                    match_id,
                )
                return None

            if match.status == "completed":
                return {"event": "match_completed"}

            innings = db.execute(
                select(Innings)
                .where(
                    Innings.id == match.current_innings_id,
                    Innings.match_id == match.id,
                )
                .with_for_update()
            ).scalar_one_or_none()

            if innings is None:
                logger.error(
                    "Current simulator innings not found for match %s.",
                    match_id,
                )
                return None

            if innings.status != "in_progress":
                logger.warning(
                    "Current innings is not in progress for match %s.",
                    match_id,
                )
                return None

            # Recover safely if the innings was already at its limit.
            innings_finished = (
                innings.total_wickets >= MAX_WICKETS
                or innings.legal_balls >= DEMO_OVERS_LIMIT * 6
            )

            if innings_finished:
                completed_number = innings.innings_number
                completed_score = (
                    f"{innings.total_runs}/{innings.total_wickets}"
                )

                next_innings = complete_innings(
                    db,
                    match,
                    innings,
                )

                match_completed = match.status == "completed"

                result = {
                    "event": (
                        "match_completed"
                        if match_completed
                        else "innings_completed"
                    ),
                    "completed_innings_number": completed_number,
                    "completed_score": completed_score,
                    "next_innings_number": (
                        next_innings.innings_number
                        if next_innings else None
                    ),
                    "next_batting_team": (
                        next_innings.batting_team
                        if next_innings else None
                    ),
                    "next_bowling_team": (
                        next_innings.bowling_team
                        if next_innings else None
                    ),
                    "last_seq": match.last_ball_seq,
                }

                db.commit()
                return result

            # Generate and save the next delivery.
            data = generate_delivery(db, match, innings)

            ball = record_ball(
                db,
                match,
                innings,
                data,
            )

            db.flush()

            # Check whether this delivery completed the innings.
            next_innings = complete_innings(
                db,
                match,
                innings,
            )

            match_completed = match.status == "completed"

            result = {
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
                "next_innings_id": (
                    next_innings.id if next_innings else None
                ),
                "match_completed": match_completed,
            }

            # Commit before broadcasting, including the final delivery.
            db.commit()

            return result

        except Exception:
            db.rollback()
            logger.exception(
                "Failed to simulate delivery for match %s.",
                match_id,
            )
            return None


async def run_match_simulator(match_id: str):
    """Run the simulator for one specific match."""

    logger.info(
        "Krikbuzz simulator started for match %s.",
        match_id,
    )

    while True:
        try:
            result = await asyncio.to_thread(
                simulate_one_delivery,
                match_id,
            )

            if result is None:
                await asyncio.sleep(SIMULATOR_INTERVAL)
                continue

            if result["event"] == "match_completed":
                logger.info(
                    "Match %s has completed.",
                    match_id,
                )
                break

            if result["event"] == "innings_completed":
                logger.info(
                    "Match %s: Innings %s completed: %s. "
                    "Next innings: %s vs %s.",
                    match_id,
                    result["completed_innings_number"],
                    result["completed_score"],
                    result["next_batting_team"],
                    result["next_bowling_team"],
                )

            elif result["event"] == "ball":
                # Broadcast only after the transaction commits.
                await manager.broadcast(
                    result["match_id"],
                    result,
                )

                logger.info(
                    "Match %s: Ball broadcast: innings=%s "
                    "seq=%s score=%s/%s",
                    match_id,
                    result["innings_number"],
                    result["seq"],
                    result["innings_score"],
                    result["innings_wickets"],
                )

                if result["next_innings_id"]:
                    logger.info(
                        "Match %s: Next innings started. ID: %s",
                        match_id,
                        result["next_innings_id"],
                    )

                if result["match_completed"]:
                    logger.info(
                        "Match %s: Final delivery broadcast. "
                        "Match completed.",
                        match_id,
                    )
                    break

        except asyncio.CancelledError:
            logger.info(
                "Simulator stopped for match %s.",
                match_id,
            )
            raise

        except Exception:
            logger.exception(
                "Unexpected simulator error for match %s.",
                match_id,
            )

        await asyncio.sleep(SIMULATOR_INTERVAL)
