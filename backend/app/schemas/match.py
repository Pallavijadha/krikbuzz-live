from pydantic import BaseModel, ConfigDict


class InningsResponse(BaseModel):
    id: int
    innings_number: int
    batting_team: str
    bowling_team: str
    total_runs: int
    total_wickets: int
    legal_balls: int
    overs: str
    run_rate: float
    status: str
    prediction_target_over: int | None = None

    model_config = ConfigDict(from_attributes=True)


class MatchResponse(BaseModel):
    id: str
    team_a: str
    team_b: str
    team_a_short: str
    team_b_short: str
    venue: str | None
    status: str
    total_runs: int
    total_wickets: int
    legal_balls: int
    overs: str
    run_rate: float
    current_innings: InningsResponse | None

    model_config = ConfigDict(from_attributes=True)