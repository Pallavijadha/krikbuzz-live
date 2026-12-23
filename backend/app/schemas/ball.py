
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ExtraType = Literal["wide", "no_ball", "bye", "leg_bye"]


class BallCreate(BaseModel):
    striker: str = Field(min_length=1, max_length=100)
    non_striker: str = Field(min_length=1, max_length=100)
    bowler: str = Field(min_length=1, max_length=100)

    batter_runs: int = Field(default=0, ge=0)
    extra_runs: int = Field(default=0, ge=0)

    extra_type: ExtraType | None = None

    is_wicket: bool = False
    wicket_type: str | None = Field(default=None, max_length=50)
    dismissed_player: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def validate_delivery(self):
        if self.extra_type is None and self.extra_runs > 0:
            raise ValueError(
                "extra_type is required when extra_runs are recorded."
            )

        if self.extra_type in ("wide", "no_ball") and self.extra_runs < 1:
            raise ValueError(
                "A wide or no-ball must include at least one extra run."
            )

        if self.is_wicket and not self.wicket_type:
            raise ValueError(
                "wicket_type is required when is_wicket is true."
            )

        if not self.is_wicket and (
            self.wicket_type or self.dismissed_player
        ):
            raise ValueError(
                "Wicket details cannot be provided without a wicket."
            )

        return self


class BallResponse(BaseModel):
    id: int
    match_id: str
    innings_id: int
    seq: int

    over_number: int
    ball_number: int

    striker: str | None
    non_striker: str | None
    bowler: str | None

    batter_runs: int
    extra_runs: int
    total_runs: int
    extra_type: str | None

    is_legal: bool
    is_wicket: bool
    wicket_type: str | None
    dismissed_player: str | None

    model_config = ConfigDict(from_attributes=True)


class BallListResponse(BaseModel):
    balls: list[BallResponse]