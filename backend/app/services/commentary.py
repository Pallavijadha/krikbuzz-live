
import asyncio
import json
import logging

from groq import Groq
from sqlalchemy import func, select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.ball import Ball
from app.models.commentary import Commentary
from app.models.innings import Innings
from app.services.websocket_manager import manager

logger = logging.getLogger(__name__)

BATCH_SIZE = 3
WORKER_POLL_INTERVAL = 1
RETRY_INTERVAL = 10

client = (
    Groq(api_key=settings.GROQ_API_KEY)
    if settings.GROQ_API_KEY
    else None
)


def build_delivery_data(db, ball: Ball) -> dict:
    """Build factual data for one delivery using stored database records."""

    innings = db.get(Innings, ball.innings_id)

    if innings is None:
        raise ValueError(f"Innings not found for ball {ball.id}")

    previous_balls = db.scalars(
        select(Ball).where(
            Ball.innings_id == ball.innings_id,
            Ball.seq <= ball.seq,
        ).order_by(Ball.seq)
    ).all()

    return {
        "seq": ball.seq,
        "innings": innings.innings_number,
        "batting_team": innings.batting_team,
        "bowling_team": innings.bowling_team,
        "over": ball.over_number,
        "ball": ball.ball_number,
        "striker": ball.striker,
        "bowler": ball.bowler,
        "batter_runs": ball.batter_runs,
        "extra_runs": ball.extra_runs,
        "total_runs": ball.total_runs,
        "extra_type": ball.extra_type,
        "is_legal": ball.is_legal,
        "is_wicket": ball.is_wicket,
        "wicket_type": ball.wicket_type,
        "dismissed_player": ball.dismissed_player,
        "score_after_delivery": sum(
            item.total_runs for item in previous_balls
        ),
        "wickets_after_delivery": sum(
            1 for item in previous_balls if item.is_wicket
        ),
        "legal_balls_after_delivery": sum(
            1 for item in previous_balls if item.is_legal
        ),
    }


def generate_commentary_batch(
    match_id: str,
    sequences: list[int],
) -> list[dict] | None:
    """
    Generate commentary for multiple deliveries in one Groq request.
    Save each commentary against its corresponding ball.
    """

    if client is None:
        logger.error("Groq API key is not configured.")
        return None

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
                raise ValueError("One or more requested balls were not found.")

            contexts = []

            for ball in balls:
                existing = db.execute(
                    select(Commentary).where(
                        Commentary.ball_id == ball.id
                    )
                ).scalar_one_or_none()

                if existing is not None:
                    continue

                contexts.append(build_delivery_data(db, ball))

            if not contexts:
                return []

            prompt = f"""
Generate one separate cricket commentary sentence for every
delivery in the supplied JSON data.

STRICT RULES:
1. Use only the supplied data.
2. Return exactly one commentary for each supplied sequence number.
3. Never omit or duplicate a sequence number.
4. Never invent match events, player reactions, shot locations,
   statistics, targets or results.
5. Mention a wicket only when is_wicket is true.
6. Mention dismissal details only when explicitly supplied.
7. Use total_runs for the total runs from a delivery.
8. Describe extras only when extra_type is supplied.
9. Distinguish batting_team from bowling_team correctly.
10. Each commentary must be a concise sentence under 25 words.
11. Keep the innings score and wickets consistent with the data.
12. Do not describe future events.

Return valid JSON in exactly this structure:
{{
  "commentaries": [
    {{
      "seq": 123,
      "commentary_text": "Commentary sentence."
    }}
  ]
}}

Recorded delivery data:
{json.dumps(contexts, ensure_ascii=False)}
"""

            response = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a factual live cricket commentator. "
                            "Return only valid JSON. Never invent facts."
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
                raise ValueError("Groq returned an invalid commentary list.")

            expected_sequences = {
                item["seq"] for item in contexts
            }

            generated_by_seq = {}

            for item in generated:
                seq = item.get("seq")
                text = item.get("commentary_text")

                if seq not in expected_sequences:
                    raise ValueError(
                        f"Unexpected commentary sequence: {seq}"
                    )

                if seq in generated_by_seq:
                    raise ValueError(
                        f"Duplicate commentary sequence: {seq}"
                    )

                if not isinstance(text, str) or not text.strip():
                    raise ValueError(
                        f"Empty commentary for sequence: {seq}"
                    )

                generated_by_seq[seq] = text.strip()

            if set(generated_by_seq) != expected_sequences:
                raise ValueError(
                    "Groq did not generate commentary for every delivery."
                )

            events = []

            for ball in balls:
                if ball.seq not in generated_by_seq:
                    continue

                existing = db.execute(
                    select(Commentary).where(
                        Commentary.ball_id == ball.id
                    )
                ).scalar_one_or_none()

                if existing is not None:
                    continue

                innings = db.get(Innings, ball.innings_id)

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
                "Saved %s AI commentary records for sequences %s",
                len(events),
                sequences,
            )

            return events

        except Exception:
            db.rollback()
            logger.exception(
                "Groq batch commentary generation failed: "
                "match=%s sequences=%s",
                match_id,
                sequences,
            )
            return None


async def run_commentary_worker(match_id: str = "demo"):
    """
    Process new deliveries in batches.
    The live ball feed is independent of this worker.
    """

    if client is None:
        logger.error("Commentary worker cannot start: Groq key missing.")
        return

    # Skip the historical backlog. Start with new deliveries only.
    with SessionLocal() as db:
        last_processed_seq = db.scalar(
            select(func.max(Ball.seq)).where(
                Ball.match_id == match_id
            )
        ) or 0

    logger.info(
        "Commentary worker started for %s at sequence %s",
        match_id,
        last_processed_seq,
    )

    while True:
        try:
            with SessionLocal() as db:
                balls = db.scalars(
                    select(Ball)
                    .where(
                        Ball.match_id == match_id,
                        Ball.seq > last_processed_seq,
                    )
                    .order_by(Ball.seq)
                    .limit(BATCH_SIZE)
                ).all()

                sequences = [ball.seq for ball in balls]

            # Wait until a complete batch is available.
            if len(sequences) < BATCH_SIZE:
                await asyncio.sleep(WORKER_POLL_INTERVAL)
                continue

            events = await asyncio.to_thread(
                generate_commentary_batch,
                match_id,
                sequences,
            )

            # Keep the same batch pending if generation fails.
            if events is None:
                await asyncio.sleep(RETRY_INTERVAL)
                continue

            # Broadcast only after successful database persistence.
            for event in events:
                await manager.broadcast(match_id, event)

            last_processed_seq = sequences[-1]

        except asyncio.CancelledError:
            logger.info("Commentary worker stopped.")
            raise

        except Exception:
            logger.exception("Unexpected commentary worker error.")
            await asyncio.sleep(RETRY_INTERVAL)
