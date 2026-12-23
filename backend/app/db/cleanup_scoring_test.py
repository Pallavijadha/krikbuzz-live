
from app.db.session import SessionLocal
from app.models.ball import Ball
from app.models.match import Match
from app.models.innings import Innings

db = SessionLocal()

try:
    match = db.query(Match).filter(Match.id == "demo").with_for_update().first()

    if match is None:
        raise ValueError("Demo match not found.")

    innings = db.query(Innings).filter(
        Innings.id == match.current_innings_id,
        Innings.match_id == match.id,
    ).with_for_update().first()

    if innings is None:
        raise ValueError("Current innings not found.")

    test_ball = db.query(Ball).filter(
        Ball.match_id == "demo",
        Ball.seq == 1,
    ).first()

    if test_ball is None:
        print("No test ball found. Nothing to clean.")
    else:
        if (
            test_ball.striker != "Virat Kohli"
            or test_ball.non_striker != "Rohit Sharma"
            or test_ball.bowler != "Pat Cummins"
        ):
            raise ValueError("Ball does not match the known test delivery. Aborting.")

        if match.last_ball_seq != 1 or innings.legal_balls != 1:
            raise ValueError("Unexpected match state. Aborting cleanup.")

        db.delete(test_ball)

        match.total_runs = 0
        match.total_wickets = 0
        match.legal_balls = 0
        match.last_ball_seq = 0
        match.current_over = 0

        innings.total_runs = 0
        innings.total_wickets = 0
        innings.legal_balls = 0

        db.commit()
        print("Test delivery removed and demo score restored.")

except Exception:
    db.rollback()
    raise

finally:
    db.close()
