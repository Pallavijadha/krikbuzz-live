import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.matches import build_match_response, match_state_query
from app.db.session import Base
from app.models import Ball, Innings, Match, Prediction, PredictionScore, User
from app.schemas.ball import BallCreate
from app.services.prediction import (
    get_prediction_points,
    get_runs_bucket,
    score_completed_over,
    submit_prediction,
)
from app.services.scoring import record_ball


class PredictionWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

        self.match = Match(
            id="demo",
            team_a="India",
            team_b="Australia",
            team_a_short="IND",
            team_b_short="AUS",
            total_runs=0,
            total_wickets=0,
            legal_balls=0,
            current_over=0,
            last_ball_seq=0,
        )
        self.db.add(self.match)
        self.db.flush()

        self.innings = Innings(
            match_id=self.match.id,
            innings_number=1,
            batting_team="India",
            bowling_team="Australia",
            total_runs=0,
            total_wickets=0,
            legal_balls=0,
            status="in_progress",
        )
        self.db.add(self.innings)
        self.db.flush()
        self.match.current_innings_id = self.innings.id

        self.users = [
            User(
                name=f"Fan {number}",
                email=f"fan{number}@example.com",
                password_hash="test-hash",
                role="fan",
                is_active=True,
            )
            for number in range(3)
        ]
        self.db.add_all(self.users)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def get_prediction_target(self):
        row = self.db.execute(
            match_state_query().where(Match.id == self.match.id)
        ).first()

        return build_match_response(*row).current_innings.prediction_target_over

    def record_delivery(
        self,
        batter_runs=0,
        extra_runs=0,
        extra_type=None,
    ):
        return record_ball(
            self.db,
            self.match,
            self.innings,
            BallCreate(
                striker="Batter",
                non_striker="Partner",
                bowler="Bowler",
                batter_runs=batter_runs,
                extra_runs=extra_runs,
                extra_type=extra_type,
            ),
        )

    def test_prediction_target_accounts_for_over_starting_with_wide(self):
        self.assertEqual(self.get_prediction_target(), 1)

        self.record_delivery(extra_runs=1, extra_type="wide")

        self.assertEqual(self.innings.legal_balls, 0)
        self.assertEqual(self.get_prediction_target(), 2)

        with self.assertRaisesRegex(
            ValueError,
            "next upcoming over: 2",
        ):
            submit_prediction(
                self.db,
                self.match.id,
                self.users[0].id,
                innings_number=1,
                over_number=1,
                bucket="0-5",
            )

        self.innings.legal_balls = 120
        self.db.flush()
        self.assertIsNone(self.get_prediction_target())

    def test_predictions_are_unique_and_scored_after_six_legal_balls(self):
        buckets = ["0-5", "6-10", "11+"]

        for user, bucket in zip(self.users, buckets):
            submit_prediction(
                self.db,
                self.match.id,
                user.id,
                innings_number=1,
                over_number=1,
                bucket=bucket,
            )

        with self.assertRaisesRegex(ValueError, "already predicted"):
            submit_prediction(
                self.db,
                self.match.id,
                self.users[0].id,
                innings_number=1,
                over_number=1,
                bucket="0-5",
            )

        self.record_delivery(extra_runs=1, extra_type="wide")

        for _ in range(5):
            self.record_delivery(batter_runs=1)

        self.assertEqual(
            self.db.query(PredictionScore).count(),
            0,
        )

        self.record_delivery(batter_runs=1)

        scores = {
            score.user_id: score
            for score in self.db.query(PredictionScore).all()
        }
        self.assertEqual(scores[self.users[0].id].points, 3)
        self.assertEqual(scores[self.users[1].id].points, 10)
        self.assertEqual(scores[self.users[2].id].points, 3)
        self.assertEqual(scores[self.users[1].id].correct_predictions, 1)
        self.assertTrue(
            all(score.total_predictions == 1 for score in scores.values())
        )
        self.assertEqual(
            self.db.query(Prediction).filter(
                Prediction.scored_at.is_not(None)
            ).count(),
            3,
        )

        self.assertEqual(
            score_completed_over(
                self.db,
                self.match.id,
                self.innings.id,
                self.innings.innings_number,
                over_number=1,
            ),
            0,
        )

    def test_bucket_boundaries_and_point_awards(self):
        self.assertEqual(get_runs_bucket(5), "0-5")
        self.assertEqual(get_runs_bucket(6), "6-10")
        self.assertEqual(get_runs_bucket(10), "6-10")
        self.assertEqual(get_runs_bucket(11), "11+")

        self.assertEqual(get_prediction_points("0-5", "0-5"), 10)
        self.assertEqual(get_prediction_points("0-5", "6-10"), 3)
        self.assertEqual(get_prediction_points("6-10", "11+"), 3)
        self.assertEqual(get_prediction_points("0-5", "11+"), 0)


if __name__ == "__main__":
    unittest.main()
