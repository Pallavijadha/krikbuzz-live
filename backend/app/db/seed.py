
from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings


def seed_demo_match():
    db = SessionLocal()

    try:
        # Find the permanent demo match.
        match = db.query(Match).filter(
            Match.id == "demo"
        ).first()

        if not match:
            match = Match(
                id="demo",
                team_a="India",
                team_b="Australia",
                team_a_short="IND",
                team_b_short="AUS",
                venue="Krikbuzz Demo Stadium",
                status="live",
                current_innings_id=None,
                total_runs=0,
                total_wickets=0,
                legal_balls=0,
                current_over=0,
                last_ball_seq=0,
            )

            db.add(match)
            db.commit()
            db.refresh(match)

            print("Demo match created successfully.")

        else:
            print("Demo match already exists.")

        # Find or create the first innings.
        innings = db.query(Innings).filter(
            Innings.match_id == "demo",
            Innings.innings_number == 1,
        ).first()

        if not innings:
            innings = Innings(
                match_id="demo",
                innings_number=1,
                batting_team=match.team_a,
                bowling_team=match.team_b,
                total_runs=0,
                total_wickets=0,
                legal_balls=0,
                status="in_progress",
            )

            db.add(innings)
            db.commit()
            db.refresh(innings)

            print("First innings created successfully.")

        else:
            print("First innings already exists.")

        # Link the current innings to the match.
        if match.current_innings_id != innings.id:
            match.current_innings_id = innings.id
            db.commit()

        print("Demo match initialization completed.")
        print(f"Match ID: {match.id}")
        print(f"Current innings ID: {innings.id}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_match()
