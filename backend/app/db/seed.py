
from app.db.session import SessionLocal
from app.models.match import Match
from app.models.innings import Innings
from app.models.team import Team
from app.models.player import Player
from app.models.match_squad import MatchSquad


DEMO_MATCH_ID = "demo"

DEMO_TEAMS = [
    {
        "name": "India",
        "short_name": "IND",
        "players": [
            ("India Player 01", "batter"),
            ("India Player 02", "batter"),
            ("India Player 03", "batter"),
            ("India Player 04", "batter"),
            ("India Player 05", "wicketkeeper"),
            ("India Player 06", "all_rounder"),
            ("India Player 07", "all_rounder"),
            ("India Player 08", "all_rounder"),
            ("India Player 09", "bowler"),
            ("India Player 10", "bowler"),
            ("India Player 11", "bowler"),
        ],
    },
    {
        "name": "Australia",
        "short_name": "AUS",
        "players": [
            ("Australia Player 01", "batter"),
            ("Australia Player 02", "batter"),
            ("Australia Player 03", "batter"),
            ("Australia Player 04", "batter"),
            ("Australia Player 05", "wicketkeeper"),
            ("Australia Player 06", "all_rounder"),
            ("Australia Player 07", "all_rounder"),
            ("Australia Player 08", "all_rounder"),
            ("Australia Player 09", "bowler"),
            ("Australia Player 10", "bowler"),
            ("Australia Player 11", "bowler"),
        ],
    },
]


def seed_demo():
    db = SessionLocal()

    try:
        # 1. Create or retrieve the teams.
        teams = {}

        for team_data in DEMO_TEAMS:
            team = (
                db.query(Team)
                .filter(Team.name == team_data["name"])
                .first()
            )

            if not team:
                team = Team(
                    name=team_data["name"],
                    short_name=team_data["short_name"],
                )
                db.add(team)
                db.flush()

            teams[team_data["name"]] = team

        db.commit()

        # 2. Create or retrieve the new match.
        match = (
            db.query(Match)
            .filter(Match.id == DEMO_MATCH_ID)
            .first()
        )

        if not match:
            match = Match(
                id=DEMO_MATCH_ID,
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
            print(f"Created {DEMO_MATCH_ID} match.")

        else:
            print(f"{DEMO_MATCH_ID} match already exists.")

        # 3. Create or retrieve players and add them to the match squad.
        for team_data in DEMO_TEAMS:
            team = teams[team_data["name"]]

            for player_name, player_role in team_data["players"]:
                player = (
                    db.query(Player)
                    .filter(
                        Player.team_id == team.id,
                        Player.name == player_name,
                    )
                    .first()
                )

                if not player:
                    player = Player(
                        team_id=team.id,
                        name=player_name,
                        role=player_role,
                        is_active=True,
                    )
                    db.add(player)
                    db.flush()

                squad_entry = (
                    db.query(MatchSquad)
                    .filter(
                        MatchSquad.match_id == DEMO_MATCH_ID,
                        MatchSquad.player_id == player.id,
                    )
                    .first()
                )

                if not squad_entry:
                    db.add(
                        MatchSquad(
                            match_id=DEMO_MATCH_ID,
                            player_id=player.id,
                            is_playing=True,
                            is_captain=False,
                            is_wicketkeeper=(
                                player_role == "wicketkeeper"
                            ),
                        )
                    )

        db.commit()

        # 4. Create the first innings if it does not exist.
        innings = (
            db.query(Innings)
            .filter(
                Innings.match_id == DEMO_MATCH_ID,
                Innings.innings_number == 1,
            )
            .first()
        )

        if not innings:
            innings = Innings(
                match_id=DEMO_MATCH_ID,
                innings_number=1,
                batting_team="India",
                bowling_team="Australia",
                total_runs=0,
                total_wickets=0,
                legal_balls=0,
                status="in_progress",
            )
            db.add(innings)
            db.commit()
            db.refresh(innings)

            print("Created first innings.")

        # 5. Link the first innings only when no current innings exists.
        if (
            match.current_innings_id is None
            and match.status != "completed"
        ):
            match.current_innings_id = innings.id
            db.commit()

        print("\nDemo initialization completed.")
        print("Match ID:", match.id)
        print("Current innings ID:", match.current_innings_id)
        print("Teams:", db.query(Team).count())
        print(
            "Demo players:",
            db.query(MatchSquad)
            .filter(MatchSquad.match_id == DEMO_MATCH_ID)
            .count(),
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_demo()
