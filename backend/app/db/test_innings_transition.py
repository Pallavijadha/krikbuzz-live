
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings
from app.services.scoring import complete_innings


db = SessionLocal()

try:
    match = db.execute(
        select(Match)
        .where(Match.id == "demo")
        .with_for_update()
    ).scalar_one()

    current_innings = db.execute(
        select(Innings)
        .where(Innings.id == match.current_innings_id)
        .with_for_update()
    ).scalar_one()

    print("BEFORE TRANSITION")
    print("Current innings:", current_innings.innings_number)
    print("Current score:", current_innings.total_runs)
    print("Wickets:", current_innings.total_wickets)
    print("Legal balls:", current_innings.legal_balls)

    next_innings = complete_innings(
        db,
        match,
        current_innings,
    )

    if next_innings is None:
        raise RuntimeError(
            "Innings transition did not happen."
        )

    db.flush()

    print("\nAFTER TRANSITION")
    print("Completed innings:", current_innings.status)
    print("New innings ID:", next_innings.id)
    print("New innings number:", next_innings.innings_number)
    print("New batting team:", next_innings.batting_team)
    print("New bowling team:", next_innings.bowling_team)
    print("New score:", next_innings.total_runs)
    print("New wickets:", next_innings.total_wickets)
    print("New legal balls:", next_innings.legal_balls)
    print("Match current innings ID:", match.current_innings_id)

    db.rollback()

    print("\nROLLBACK SUCCESSFUL")

except Exception:
    db.rollback()
    raise

finally:
    db.close()
