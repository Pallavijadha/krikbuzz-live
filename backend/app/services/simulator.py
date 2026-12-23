
import asyncio
import logging
import random

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings
from app.schemas.ball import BallCreate
from app.services.scoring import (
    record_ball,
    complete_innings,
    MAX_WICKETS,
    DEMO_OVERS_LIMIT,
)
from app.services.websocket_manager import manager
# from app.services.commentary import generate_and_broadcast_commentary
logger = logging.getLogger(__name__)

SIMULATOR_INTERVAL = 3

BATTERS = [
    "Virat Kohli",
    "Rohit Sharma",
    "Shubman Gill",
    "KL Rahul",
    "Hardik Pandya",
    "Ravindra Jadeja",
]

BOWLERS = [
    "Pat Cummins",
    "Mitchell Starc",
    "Josh Hazlewood",
    "Adam Zampa",
]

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


def generate_delivery() -> BallCreate:
    batter_runs, extra_runs, extra_type, is_wicket = random.choice(
        DELIVERY_OUTCOMES
    )

    striker = random.choice(BATTERS)
    non_striker = random.choice(
        [batter for batter in BATTERS if batter != striker]
    )

    return BallCreate(
        striker=striker,
        non_striker=non_striker,
        bowler=random.choice(BOWLERS),
        batter_runs=batter_runs,
        extra_runs=extra_runs,
        extra_type=extra_type,
        is_wicket=is_wicket,
        wicket_type="bowled" if is_wicket else None,
        dismissed_player=striker if is_wicket else None,
    )


def simulate_one_delivery() -> dict | None:
    with SessionLocal() as db:
        try:
            match = db.execute(
                select(Match)
                .where(Match.id == "demo")
                .with_for_update()
            ).scalar_one_or_none()

            if match is None:
                logger.error("Demo match not found.")
                return None

            innings = db.execute(
                select(Innings)
                .where(
                    Innings.id == match.current_innings_id,
                    Innings.match_id == match.id,
                )
                .with_for_update()
            ).scalar_one_or_none()

            if innings is None:
                logger.error("Current demo innings not found.")
                return None

            if innings.status != "in_progress":
                logger.warning("Current innings is not in progress.")
                return None

            # Check whether the previous delivery ended the innings.
            innings_finished = (
                innings.total_wickets >= MAX_WICKETS
                or innings.legal_balls >= DEMO_OVERS_LIMIT * 6
            )

            if innings_finished:
                completed_innings = complete_innings(
                    db,
                    match,
                    innings,
                )

                if completed_innings is None:
                    db.rollback()
                    return None

                result = {
                    "event": "innings_completed",
                    "completed_innings_number": innings.innings_number,
                    "completed_score": (
                        f"{innings.total_runs}/{innings.total_wickets}"
                    ),
                    "next_innings_number": completed_innings.innings_number,
                    "next_batting_team": completed_innings.batting_team,
                    "next_bowling_team": completed_innings.bowling_team,
                    "next_innings_id": completed_innings.id,
                    "last_seq": match.last_ball_seq,
                }

                db.commit()
                return result

            # Generate and record the next delivery.
            data = generate_delivery()

            ball = record_ball(db, match, innings, data)

            db.flush()

            # Check whether this delivery completed the innings.
            completed_innings = complete_innings(
                db,
                match,
                innings,
            )

            # Prepare the complete WebSocket ball event.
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
                    completed_innings.id
                    if completed_innings
                    else None
                ),
            }

            # Commit first. Never broadcast an uncommitted ball.
            db.commit()

            return result

        except Exception:
            db.rollback()
            logger.exception("Failed to simulate delivery.")
            return None


async def run_demo_simulator():
    logger.info("Krikbuzz demo simulator started.")

    while True:
        try:
            result = await asyncio.to_thread(simulate_one_delivery)

            if result:
                if result["event"] == "innings_completed":
                    logger.info(
                        "Innings %s completed: %s. "
                        "Innings %s started: %s vs %s. "
                        "Last sequence: %s",
                        result["completed_innings_number"],
                        result["completed_score"],
                        result["next_innings_number"],
                        result["next_batting_team"],
                        result["next_bowling_team"],
                        result["last_seq"],
                    )

                else:
                    # Broadcast only after the database commit.
                    await manager.broadcast(
                        result["match_id"],
                        result,
                    )


                                        # Generate AI commentary without blocking live delivery.
                    # asyncio.create_task(
                    #     generate_and_broadcast_commentary(
                    #         result["match_id"],
                    #         result["seq"],
                    #     )
                    # )

                    logger.info(
                        "Ball recorded and broadcast: "
                        "innings=%s seq=%s score=%s/%s",
                        result["innings_number"],
                        result["seq"],
                        result["innings_score"],
                        result["innings_wickets"],
                    )

                    if result["next_innings_id"]:
                        logger.info(
                            "Innings %s completed. Next innings ID: %s",
                            result["innings_number"],
                            result["next_innings_id"],
                        )

        except asyncio.CancelledError:
            logger.info("Krikbuzz demo simulator stopped.")
            raise

        except Exception:
            logger.exception("Unexpected simulator error.")

        await asyncio.sleep(SIMULATOR_INTERVAL)
