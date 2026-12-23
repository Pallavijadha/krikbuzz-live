
from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings
from app.models.ball import Ball
from app.services.scoring import record_ball
from app.schemas.ball import BallCreate

db = SessionLocal()

try:
    match = db.query(Match).filter(Match.id == "demo").first()

    innings = db.query(Innings).filter(
        Innings.id == match.current_innings_id,
        Innings.match_id == match.id,
    ).first()

    original = {
        "runs": match.total_runs,
        "wickets": match.total_wickets,
        "legal_balls": match.legal_balls,
        "seq": match.last_ball_seq,
        "innings_runs": innings.total_runs,
        "innings_wickets": innings.total_wickets,
        "innings_legal_balls": innings.legal_balls,
    }

    data = BallCreate(
        striker="Virat Kohli",
        non_striker="Rohit Sharma",
        bowler="Pat Cummins",
    )

    ball = record_ball(db, match, innings, data)
    db.flush()

    print("Ball staged successfully.")
    print("Sequence:", ball.seq)
    print("Score before rollback:", match.total_runs)

    db.rollback()
    db.expire_all()

    match = db.query(Match).filter(Match.id == "demo").first()

    innings = db.query(Innings).filter(
        Innings.id == match.current_innings_id
    ).first()

    remaining_balls = db.query(Ball).filter(
        Ball.match_id == "demo"
    ).count()

    assert match.total_runs == original["runs"]
    assert match.total_wickets == original["wickets"]
    assert match.legal_balls == original["legal_balls"]
    assert match.last_ball_seq == original["seq"]

    assert innings.total_runs == original["innings_runs"]
    assert innings.total_wickets == original["innings_wickets"]
    assert innings.legal_balls == original["innings_legal_balls"]

    assert remaining_balls == 0

    print("Rollback successful!")
    print("Remaining balls:", remaining_balls)
    print("Demo score restored:", match.total_runs, "/", match.total_wickets)

except Exception:
    db.rollback()
    raise

finally:
    db.close()
