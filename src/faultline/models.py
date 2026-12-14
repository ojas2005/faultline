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


class Bundle(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    question: str = Field(min_length=1, max_length=1000)
    evidence: list[Evidence] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [e.id for e in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate evidence IDs")
        return self


class Citation(StrictModel):
    evidence_id: str = Field(pattern=r"^E[0-9]{3,6}$")
    quote: str = Field(min_length=8, max_length=1000)


class Finding(StrictModel):
    claim: str = Field(min_length=1, max_length=1200)
    confidence: Literal["low", "medium", "high"]
    supporting: list[Citation] = Field(min_length=1, max_length=10)
    contradicting: list[Citation] = Field(max_length=10)
    next_check: str = Field(min_length=1, max_length=1000)


class Analysis(StrictModel):
    findings: list[Finding] = Field(min_length=1, max_length=8)
    unknowns: list[str] = Field(max_length=10)


class AgentResult(StrictModel):
    role: Literal["telemetry", "changes", "dependencies", "skeptic"]
    analysis: Analysis
    cost_usd: float = Field(ge=0, allow_inf_nan=False)
    session_id: str | None = None


class Investigation(StrictModel):
    coordinator_cost_usd: float = Field(default=0, ge=0)
    coordinator_session_id: str | None = None
    title: str
    mode: Literal["demo", "live"]
    bundle_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    results: list[AgentResult]
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)
