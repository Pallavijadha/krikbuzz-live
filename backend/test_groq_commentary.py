
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.ball import Ball
from app.models.commentary import Commentary
from app.services.commentary import generate_commentary_for_ball


with SessionLocal() as db:
    ball = db.execute(
        select(Ball)
        .where(Ball.match_id == "demo")
        .order_by(Ball.seq.desc())
    ).scalars().first()

    if ball is None:
        print("No recorded demo ball found.")
    else:
        print("Testing match:", ball.match_id)
        print("Testing ball sequence:", ball.seq)

        event = generate_commentary_for_ball(
            ball.match_id,
            ball.seq,
        )

        if event:
            print("\nCOMMENTARY GENERATED")
            print("Text:", event["commentary_text"])
            print("Provider:", event["ai_provider"])
            print("Sequence:", event["seq"])
        else:
            print(
                "\nNo new commentary generated. "
                "Check whether commentary already exists "
                "or inspect backend logs."
            )
