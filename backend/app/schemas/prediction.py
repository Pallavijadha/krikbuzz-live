
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


PredictionBucket = Literal["0-5", "6-10", "11+"]


class PredictionCreate(BaseModel):
    innings: int = Field(ge=1)
    over: int = Field(ge=1, le=20)
    bucket: PredictionBucket


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    match_id: str
    innings_number: int
    over_number: int
    bucket: PredictionBucket
    created_at: datetime
