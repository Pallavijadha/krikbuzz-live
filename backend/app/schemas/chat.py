
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatMessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Chat message cannot be empty.")

        return value


class ChatMessageResponse(BaseModel):
    id: int
    user_id: int
    match_id: str
    text: str
    moderation_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
