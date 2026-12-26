
import asyncio
import json
import logging
import time

from groq import Groq, RateLimitError
from sqlalchemy import func, select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.ball import Ball
from app.models.commentary import Commentary
from app.models.innings import Innings
from app.models.match import Match
from app.services.websocket_manager import manager


logger = logging.getLogger(__name__)

BATCH_SIZE = 3
WORKER_POLL_INTERVAL = 1
PARTIAL_BATCH_WAIT = 8
RETRY_INTERVAL = 10

client = (
    Groq(api_key=settings.GROQ_API_KEY)
    if settings.GROQ_API_KEY
    else None
)


def build_delivery_data(db, ball: Ball) -> dict:
    """Build factual delivery context directly from database records."""

    innings = db.get(Innings, ball.innings_id)

    if innings is None:
        raise ValueError(f"Innings not found for ball {ball.id}")

    previous_balls = db.scalars(
        select(Ball)
        .where(
            Ball.innings_id == ball.innings_id,
            Ball.seq <= ball.seq,
        )
        .order_by(Ball.seq)
    ).all()

    score = sum(item.total_runs for item in previous_balls)
    wickets = sum(1 for item in previous_balls if item.is_wicket)
    legal_balls = sum(1 for item in previous_balls if item.is_legal)

    return {
        "seq": ball.seq,
        "innings_number": innings.innings_number,
        "batting_team": innings.batting_team,
        "bowling_team": innings.bowling_team,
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
        "score_after_delivery": score,
        "wickets_after_delivery": wickets,
        "legal_balls_after_delivery": legal_balls,
    }


def generate_commentary_batch(
    match_id: str,
    sequences: list[int],
) -> list[dict] | None:
    """Generate and persist AI commentary for a batch of deliveries."""

    if client is None:
        logger.error("Groq API key is not configured.")
        return None

    if not sequences:
        return []

    with SessionLocal() as db:
        try:
            balls = db.scalars(
                select(Ball)
                .where(
                    Ball.match_id == match_id,
                    Ball.seq.in_(sequences),
                )
                .order_by(Ball.seq)
            ).all()

            if len(balls) != len(sequences):
                raise ValueError(
                    "One or more requested balls were not found."
                )

            contexts = []
            pending_balls = []

            for ball in balls:
                existing = db.execute(
                    select(Commentary).where(
                        Commentary.ball_id == ball.id
                    )
                ).scalar_one_or_none()

                if existing is not None:
                    continue

                contexts.append(build_delivery_data(db, ball))
                pending_balls.append(ball)

            if not contexts:
                return []

            prompt = f"""
Write one short, factual cricket commentary sentence for each delivery.

IMPORTANT RULES:
- Use only the supplied delivery data.
- Return exactly one item for each supplied sequence.
- Never invent a shot, field placement, player reaction or match event.
- Never invent a wicket or dismissal.
- Mention a wicket only when is_wicket is true.
- Mention dismissal details only when explicitly provided.
- Use batting_team and bowling_team exactly as supplied.
- Do not confuse the batting and bowling teams.
- Do not calculate or announce the innings score.
- Do not announce targets, required run rates or match results.
- Do not predict what happens next.
- Do not assume that an over has finished.
- Describe extras only when extra_type is supplied.
- Keep each sentence concise and under 25 words.
- If the delivery has no distinctive event, describe it neutrally.
- Do not use facts from other deliveries.

Return valid JSON in this exact structure:
{{
  "commentaries": [
    {{
      "seq": 123,
      "commentary_text": "A concise factual sentence."
    }}
  ]
}}

Delivery data:
{json.dumps(contexts, ensure_ascii=False)}
"""

            response = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a factual cricket commentator. "
                            "Never invent events or statistics. "
                            "Return only valid JSON."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=350,
                reasoning_effort="low",
                include_reasoning=False,
                temperature=0,
            )

            content = response.choices[0].message.content or ""
            result = json.loads(content)

            generated = result.get("commentaries")

            if not isinstance(generated, list):
                raise ValueError("Invalid commentary response.")

            expected_sequences = {
                item["seq"] for item in contexts
            }

            generated_by_seq = {}

            for item in generated:
                if not isinstance(item, dict):
                    raise ValueError("Invalid commentary item.")

                seq = item.get("seq")
                commentary_text = item.get("commentary_text")

                # Ignore invalid sequence values.
                if type(seq) is not int:
                    logger.warning(
                        "Ignoring invalid commentary sequence: %s",
                        seq,
                    )
                    continue

                # Ignore additional sequences returned by the model.
                # These were not requested and must not be saved.
                if seq not in expected_sequences:
                    logger.warning(
                        "Ignoring unexpected commentary sequence: %s",
                        seq,
                    )
                    continue

                # Never accept duplicate requested sequences.
                if seq in generated_by_seq:
                    raise ValueError(
                        f"Duplicate commentary sequence: {seq}"
                    )

                if not isinstance(commentary_text, str):
                    raise ValueError(
                        f"Invalid commentary for sequence: {seq}"
                    )

                commentary_text = commentary_text.strip()

                if not commentary_text:
                    raise ValueError(
                        f"Empty commentary for sequence: {seq}"
                    )

                if len(commentary_text.split()) > 25:
                    raise ValueError(
                        f"Commentary exceeds 25 words for sequence: {seq}"
                    )

                generated_by_seq[seq] = commentary_text

            # Every requested sequence must have commentary.
            if set(generated_by_seq) != expected_sequences:
                missing_sequences = (
                    expected_sequences - set(generated_by_seq)
                )

                raise ValueError(
                    "Commentary is missing requested sequences: "
                    f"{sorted(missing_sequences)}"
                )

            events = []

            for ball in pending_balls:
                innings = db.get(Innings, ball.innings_id)

                if innings is None:
                    raise ValueError(
                        f"Innings not found for ball {ball.id}"
                    )

                commentary = Commentary(
                    ball_id=ball.id,
                    match_id=match_id,
                    commentary_text=generated_by_seq[ball.seq],
                    ai_provider="groq",
                )

                db.add(commentary)
                db.flush()

                events.append({
                    "type": "commentary",
                    "id": commentary.id,
                    "match_id": match_id,
                    "ball_id": ball.id,
                    "seq": ball.seq,
                    "innings_number": innings.innings_number,
                    "over_number": ball.over_number,
                    "ball_number": ball.ball_number,
                    "commentary_text": commentary.commentary_text,
                    "ai_provider": commentary.ai_provider,
                    "created_at": commentary.created_at.isoformat(),
                })

            db.commit()

            logger.info(
                "Saved %s AI commentary records for match %s, "
                "sequences %s",
                len(events),
                match_id,
                sequences,
            )

            return events

        except RateLimitError:
            db.rollback()
            raise

        except Exception:
            db.rollback()

            logger.exception(
                "Commentary generation failed: match=%s sequences=%s",
                match_id,
                sequences,
            )

            return None


def is_daily_quota_error(error: RateLimitError) -> bool:
    """Identify daily request quota exhaustion from Groq's response."""

    error_text = str(error).lower()

    daily_indicators = (
        "requests per day",
        "daily limit",
        "per day",
        "rpd",
    )

    return any(
        indicator in error_text
        for indicator in daily_indicators
    )


def get_initial_commentary_cursor(match_id: str) -> int:
    """
    Start after the latest existing ball.

    Historical deliveries are not regenerated when the backend starts.
    Only new live deliveries are processed.
    """

    with SessionLocal() as db:
        latest_ball_seq = db.scalar(
            select(func.max(Ball.seq)).where(
                Ball.match_id == match_id
            )
        )

        return latest_ball_seq or 0


def get_pending_sequences(
    match_id: str,
    last_processed_seq: int,
) -> list[int]:
    """Find deliveries without commentary."""

    with SessionLocal() as db:
        sequences = db.scalars(
            select(Ball.seq)
            .outerjoin(
                Commentary,
                Commentary.ball_id == Ball.id,
            )
            .where(
                Ball.match_id == match_id,
                Ball.seq > last_processed_seq,
                Commentary.id.is_(None),
            )
            .order_by(Ball.seq)
            .limit(BATCH_SIZE)
        ).all()

        return list(sequences)


def get_match_status(match_id: str) -> str | None:
    """Return the current match status."""

    with SessionLocal() as db:
        return db.scalar(
            select(Match.status).where(Match.id == match_id)
        )


async def run_commentary_worker(match_id: str):
    """Generate commentary while handling Groq quota exhaustion safely."""

    if client is None:
        logger.error(
            "Commentary worker cannot start: Groq API key missing."
        )
        return

    match_status = get_match_status(match_id)

    if match_status is None:
        logger.error(
            "Commentary worker cannot start: match %s not found.",
            match_id,
        )
        return

    last_processed_seq = get_initial_commentary_cursor(match_id)

    logger.info(
        "Commentary worker started: match=%s starting_after_seq=%s",
        match_id,
        last_processed_seq,
    )

    pending_since = None
    quota_disabled = False

    while True:
        try:
            match_status = get_match_status(match_id)

            if match_status is None:
                logger.error(
                    "Match %s no longer exists. Stopping commentary worker.",
                    match_id,
                )
                break

            sequences = get_pending_sequences(
                match_id,
                last_processed_seq,
            )

            if not sequences:
                pending_since = None

                if match_status == "completed":
                    logger.info(
                        "Commentary queue drained for match %s.",
                        match_id,
                    )
                    break

                await asyncio.sleep(WORKER_POLL_INTERVAL)
                continue

            if quota_disabled:
                await asyncio.sleep(WORKER_POLL_INTERVAL)
                continue

            if pending_since is None:
                pending_since = time.monotonic()

            batch_ready = len(sequences) >= BATCH_SIZE

            partial_batch_ready = (
                time.monotonic() - pending_since
                >= PARTIAL_BATCH_WAIT
            )

            if not batch_ready and not partial_batch_ready:
                await asyncio.sleep(WORKER_POLL_INTERVAL)
                continue

            try:
                events = await asyncio.to_thread(
                    generate_commentary_batch,
                    match_id,
                    sequences,
                )

            except RateLimitError as error:
                if is_daily_quota_error(error):
                    quota_disabled = True

                    logger.error(
                        "Groq daily quota exhausted for match %s. "
                        "AI commentary paused for this worker process. "
                        "Live scoring and WebSockets will continue. "
                        "Restart the backend after quota reset to retry.",
                        match_id,
                    )
                else:
                    logger.warning(
                        "Groq temporary rate limit for match %s. "
                        "Retrying after cooldown.",
                        match_id,
                    )
                    await asyncio.sleep(RETRY_INTERVAL)

                continue

            if events is None:
                await asyncio.sleep(RETRY_INTERVAL)
                continue

            for event in events:
                await manager.broadcast(match_id, event)

            last_processed_seq = sequences[-1]
            pending_since = None

        except asyncio.CancelledError:
            logger.info(
                "Commentary worker stopped for match %s.",
                match_id,
            )
            raise

        except Exception:
            logger.exception(
                "Unexpected commentary worker error: match=%s",
                match_id,
            )
            await asyncio.sleep(RETRY_INTERVAL)

    logger.info(
        "Commentary worker finished for match %s.",
        match_id,
    )
