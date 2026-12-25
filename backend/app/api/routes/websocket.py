
import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import Integer, cast, func, select

from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings
from app.models.ball import Ball
from app.services.websocket_manager import manager

logger = logging.getLogger(__name__)

router = APIRouter()

REPLAY_BATCH_SIZE = 500


async def get_match_exists(match_id: str) -> bool:
    def check():
        with SessionLocal() as db:
            result = db.execute(
                select(Match.id).where(Match.id == match_id)
            ).scalar_one_or_none()

            return result is not None

    return await asyncio.to_thread(check)


async def get_missed_balls(
    match_id: str,
    since: int,
    limit: int = REPLAY_BATCH_SIZE,
) -> list[dict]:

    def fetch():
        with SessionLocal() as db:

            # Calculate cumulative innings statistics across ALL balls
            # before applying the reconnect sequence filter.
            cumulative_runs = func.sum(Ball.total_runs).over(
                partition_by=Ball.innings_id,
                order_by=Ball.seq,
                rows=(None, 0),
            )

            cumulative_wickets = func.sum(
                cast(Ball.is_wicket, Integer)
            ).over(
                partition_by=Ball.innings_id,
                order_by=Ball.seq,
                rows=(None, 0),
            )

            cumulative_legal_balls = func.sum(
                cast(Ball.is_legal, Integer)
            ).over(
                partition_by=Ball.innings_id,
                order_by=Ball.seq,
                rows=(None, 0),
            )

            # Inner query: calculate historical totals for every ball.
            history = (
                select(
                    Ball.id.label("ball_id"),
                    Innings.innings_number.label("innings_number"),
                    cumulative_runs.label("innings_score"),
                    cumulative_wickets.label("innings_wickets"),
                    cumulative_legal_balls.label(
                        "innings_legal_balls"
                    ),
                )
                .join(Innings, Ball.innings_id == Innings.id)
                .where(Ball.match_id == match_id)
                .subquery()
            )

            # Outer query: now filter by the reconnect sequence.
            query = (
                select(
                    Ball,
                    history.c.innings_number,
                    history.c.innings_score,
                    history.c.innings_wickets,
                    history.c.innings_legal_balls,
                )
                .join(history, history.c.ball_id == Ball.id)
                .where(
                    Ball.match_id == match_id,
                    Ball.seq > since,
                )
                .order_by(Ball.seq.asc())
                .limit(limit)
            )

            rows = db.execute(query).all()

            return [
                {
                    "type": "ball",
                    "match_id": ball.match_id,
                    "seq": ball.seq,
                    "innings_id": ball.innings_id,
                    "innings_number": innings_number,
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
                    "innings_score": int(innings_score or 0),
                    "innings_wickets": int(innings_wickets or 0),
                    "innings_legal_balls": int(
                        innings_legal_balls or 0
                    ),
                }
                for (
                    ball,
                    innings_number,
                    innings_score,
                    innings_wickets,
                    innings_legal_balls,
                ) in rows
            ]

    return await asyncio.to_thread(fetch)


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str,
    since: int = 0,
):
    if since < 0:
        await websocket.close(code=1008)
        return

    if not await get_match_exists(matchId):
        await websocket.close(code=1008)
        return

    await websocket.accept()

    # Register before replay so new events are queued during replay.
    queue = await manager.connect(matchId)
    last_seq = since

    try:
        # Replay every stored ball after the supplied sequence.
        while True:
            missed_balls = await get_missed_balls(
                match_id=matchId,
                since=last_seq,
            )

            for ball in missed_balls:
                seq = ball["seq"]

                if seq <= last_seq:
                    continue

                await websocket.send_json(ball)
                last_seq = seq

            if len(missed_balls) < REPLAY_BATCH_SIZE:
                break

        # Continue with live events and recover sequence gaps.
        while True:
            event = await queue.get()

            if event.get("type") != "ball":
                await websocket.send_json(event)
                continue

            seq = event.get("seq")

            if not isinstance(seq, int) or seq <= last_seq:
                continue

            # Recover missing events before sending a later sequence.
            if seq > last_seq + 1:
                while True:
                    missing = await get_missed_balls(
                        match_id=matchId,
                        since=last_seq,
                    )

                    if not missing:
                        break

                    for ball in missing:
                        missing_seq = ball["seq"]

                        if missing_seq <= last_seq:
                            continue

                        await websocket.send_json(ball)
                        last_seq = missing_seq

                    if len(missing) < REPLAY_BATCH_SIZE:
                        break

            # Send queued event only when it is the next sequence.
            if seq == last_seq + 1:
                await websocket.send_json(event)
                last_seq = seq

    except WebSocketDisconnect:
        logger.info(
            "WebSocket disconnected: match=%s",
            matchId,
        )

    except Exception:
        logger.exception(
            "WebSocket error: match=%s",
            matchId,
        )

    finally:
        await manager.disconnect(matchId, queue)
