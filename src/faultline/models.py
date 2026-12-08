from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(StrictModel):
    id: str = Field(pattern=r"^E[0-9]{3,6}$")
    timestamp: datetime
    kind: Literal["log", "metric", "deployment", "topology", "runbook"]
    service: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=4000)

    @field_validator("timestamp")
    @classmethod
    def timezone_required(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("evidence timestamps must include a timezone")
        return value
