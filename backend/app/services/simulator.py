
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

# Serializes automatic and admin-triggered simulation
# within this backend process.
simulation_lock = asyncio.Lock()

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
    """Generate a delivery while preserving batting and bowling continuity."""

    batting_players = get_playing_players(
        db, match.id, innings.batting_team
    )
    bowling_players = get_playing_players(
        db, match.id, innings.bowling_team
    )

    if len(batting_players) < 2:
        raise ValueError("At least two batting players are required.")

    eligible_bowlers = [
        p for p in bowling_players
        if p.role in ("bowler", "all_rounder")
    ]

    if not eligible_bowlers:
        raise ValueError("No eligible bowlers found.")

    dismissed_names = set(
        db.execute(
            select(Ball.dismissed_player).where(
                Ball.innings_id == innings.id,
                Ball.is_wicket.is_(True),
                Ball.dismissed_player.is_not(None),
            )
        ).scalars().all()
    )

    available_batters = [
        p for p in batting_players
        if p.name not in dismissed_names
    ]

    if len(available_batters) < 2:
        raise ValueError("Not enough remaining batters.")

    last_ball = db.execute(
        select(Ball)
        .where(Ball.innings_id == innings.id)
        .order_by(Ball.seq.desc())
        .limit(1)
    ).scalar_one_or_none()

    # Restore the current batting pair.
    squad_names = {p.name for p in batting_players}

    if (
        last_ball
        and last_ball.striker in squad_names
        and last_ball.non_striker in squad_names
    ):
        striker_name = last_ball.striker
        non_striker_name = last_ball.non_striker

        # Replace the dismissed batter.
        if last_ball.is_wicket:
            dismissed = last_ball.dismissed_player

            replacement_candidates = [
                p for p in available_batters
                if p.name not in (striker_name, non_striker_name)
            ]

            if not replacement_candidates:
                raise ValueError("No replacement batter available.")

            replacement = random.choice(replacement_candidates).name

            if dismissed == striker_name:
                striker_name = replacement
            elif dismissed == non_striker_name:
                non_striker_name = replacement
            else:
                raise ValueError(
                    "Dismissed batter does not match batting pair."
                )

        # Change strike for odd total runs.
        if last_ball.total_runs % 2 == 1:
            striker_name, non_striker_name = (
                non_striker_name, striker_name
            )

        # Change strike at the end of a completed over.
        if last_ball.is_legal and last_ball.ball_number == 6:
            striker_name, non_striker_name = (
                non_striker_name, striker_name
            )

    else:
        # First delivery, or historical data has incompatible player names.
        striker, non_striker = random.sample(available_batters, 2)
        striker_name = striker.name
        non_striker_name = non_striker.name

    # Select the bowler for the current over.
    current_over = innings.legal_balls // 6 + 1

    bowling_squad_names = {p.name for p in bowling_players}

    if (
        last_ball
        and last_ball.over_number == current_over
        and last_ball.bowler in bowling_squad_names
    ):
        # Continue with the same bowler until the over is complete.
        bowler_name = last_ball.bowler
    else:
        previous_bowler = last_ball.bowler if last_ball else None

        # Count distinct overs bowled by each player.
        bowler_over_rows = db.execute(
            select(Ball.bowler, Ball.over_number)
            .where(Ball.innings_id == innings.id)
            .distinct()
        ).all()

        overs_by_bowler = {}

        for name, over_number in bowler_over_rows:
            overs_by_bowler.setdefault(name, set()).add(over_number)

        available_bowlers = [
            p for p in eligible_bowlers
            if len(overs_by_bowler.get(p.name, set())) < 4
            and p.name != previous_bowler
        ]

        if not available_bowlers:
            available_bowlers = [
                p for p in eligible_bowlers
                if len(overs_by_bowler.get(p.name, set())) < 4
            ]

        if not available_bowlers:
            raise ValueError(
                "No eligible bowler available for this over."
            )

        bowler_name = random.choice(available_bowlers).name

    batter_runs, extra_runs, extra_type, is_wicket = random.choice(
        DELIVERY_OUTCOMES
    )

    return BallCreate(
        striker=striker_name,
        non_striker=non_striker_name,
        bowler=bowler_name,
        batter_runs=batter_runs,
        extra_runs=extra_runs,
        extra_type=extra_type,
        is_wicket=is_wicket,
        wicket_type="bowled" if is_wicket else None,
        dismissed_player=striker_name if is_wicket else None,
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


async def simulate_and_broadcast(match_id: str) -> dict | None:
    """
    Generate and broadcast one delivery safely.

    Both automatic and admin-triggered simulation use this function.
    """

    async with simulation_lock:
        result = await asyncio.to_thread(
            simulate_one_delivery,
            match_id,
        )

        if result and result.get("type") == "ball":
            await manager.broadcast(
                result["match_id"],
                result,
            )

        return result


async def run_match_simulator(match_id: str):
    """Run the simulator on a fixed three-second schedule."""

    logger.info(
        "Krikbuzz simulator started for match %s.",
        match_id,
    )

    loop = asyncio.get_running_loop()
    next_delivery_at = loop.time()

    while True:
        try:
            result = await simulate_and_broadcast(match_id)

            if result is None:
                logger.warning(
                    "No delivery generated for %s. Retrying.",
                    match_id,
                )

            elif result["event"] == "match_completed":
                logger.error(
                    "Match %s unexpectedly completed. "
                    "Check its database status.",
                    match_id,
                )
                break

            elif result["event"] == "innings_completed":
                logger.info(
                    "Innings %s completed: %s. "
                    "Next innings: %s vs %s.",
                    result["completed_innings_number"],
                    result["completed_score"],
                    result["next_batting_team"],
                    result["next_bowling_team"],
                )

            elif result["event"] == "ball":
                logger.info(
                    "Ball broadcast: match=%s innings=%s "
                    "seq=%s score=%s/%s",
                    match_id,
                    result["innings_number"],
                    result["seq"],
                    result["innings_score"],
                    result["innings_wickets"],
                )

                if result["next_innings_id"]:
                    logger.info(
                        "Next innings started: %s",
                        result["next_innings_id"],
                    )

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

        # Maintain a fixed three-second delivery schedule.
        next_delivery_at += SIMULATOR_INTERVAL

        delay = next_delivery_at - loop.time()

        if delay > 0:
            await asyncio.sleep(delay)
        else:
            # Processing exceeded the target interval.
            next_delivery_at = loop.time()
