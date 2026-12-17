from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .quality import assess_observation

app = FastAPI(title="AquaTwin AT-MORT-001 API", version="0.1.0")


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Never echo input values, unknown field names, or request bodies.
    return JSONResponse(status_code=422, content={"detail": "invalid_synthetic_observation"})


class ObservationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cage_id: UUID
    cohort_id: UUID | None = None
    observed_at: datetime
    variable_code: str = Field(min_length=1, max_length=80)
    value: float
    unit: str = Field(min_length=1, max_length=40)
    source_id: str = Field(min_length=1, max_length=200)
    synthetic: Literal[True] = Field(description="Required: this demo accepts synthetic observations only.")

    @field_validator("synthetic", mode="before")
    @classmethod
    def require_explicit_synthetic_marker(cls, value: object) -> bool:
        if value is not True:
            raise ValueError("synthetic must be the literal JSON boolean true")
        return True


class ObservationAccepted(BaseModel):
    status: Literal["accepted", "accepted_for_review"]
    quality_flag: Literal["PASS", "REVIEW"]
    data_quality_score: float
    reasons: list[str]
    synthetic: Literal[True]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "module": "AT-MORT-001"}


@app.post("/v1/observations", response_model=ObservationAccepted)
def ingest_observation(payload: ObservationIn) -> ObservationAccepted:
    quality = assess_observation(payload.variable_code, payload.value, payload.source_id)
    if not quality.valid:
        raise HTTPException(status_code=422, detail={"quality_flag": quality.quality_flag, "reasons": quality.reasons})

    return ObservationAccepted(
        status="accepted" if quality.quality_flag == "PASS" else "accepted_for_review",
        quality_flag=quality.quality_flag,
        data_quality_score=quality.score,
        reasons=list(quality.reasons),
        synthetic=payload.synthetic,
    )
